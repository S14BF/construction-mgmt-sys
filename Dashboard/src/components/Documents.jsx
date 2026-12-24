import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';
import { useAuth } from '../auth/AuthContext';
import './Documents.css';
import {
  FaDownload,
  FaEye,
  FaFileAlt,
  FaHome,
  FaTrash,
  FaUpload,
} from 'react-icons/fa';

const DOCUMENT_CATEGORIES = {
  Owner: [
    "7/12 | Property Card", "NA Order", "Mojani Nakasha",
    "Final Layout", "Land Resume Paid Receipt", "Aadhar Card",
    "Pan Card", "Cancelled Cheque", "8 A Document", "Other"
  ],
  Architect: [
    "Design Draft", "Final Design", "Sanctional Plan",
    "Sanction Order", "3D Design"
  ],
  Sales: [
    "Search History", "7/12 Property card",
    "Sanction Plan", "KMC Order", "Sale Deed"
  ],
};

const errorMessage = (error) =>
  error.response?.data?.error || "The document request could not be completed.";

const Documents = () => {
  const { user } = useAuth();
  const [role, setRole] = useState(user.role);
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [files, setFiles] = useState({});
  const [uploadedDocs, setUploadedDocs] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let isCurrent = true;
    api.get('/projects_list')
      .then(({ data }) => {
        if (!isCurrent) return;
        setProjects(data);
        if (data.length) setSelectedProjectId(String(data[0].project_id));
      })
      .catch((requestError) => {
        if (isCurrent) setError(errorMessage(requestError));
      });
    return () => {
      isCurrent = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedProjectId) {
      setUploadedDocs([]);
      return undefined;
    }

    let isCurrent = true;
    setError('');
    api.get('/documents', { params: { project_id: selectedProjectId } })
      .then(({ data }) => {
        if (isCurrent) setUploadedDocs(data);
      })
      .catch((requestError) => {
        if (isCurrent) setError(errorMessage(requestError));
      });
    return () => {
      isCurrent = false;
    };
  }, [selectedProjectId]);

  const handleFileChange = (documentName, event) => {
    const file = event.target.files?.[0];
    if (file) setFiles((previous) => ({ ...previous, [documentName]: file }));
  };

  const handleUpload = async (documentName) => {
    const file = files[documentName];
    if (!selectedProjectId || !file) return;

    const formData = new FormData();
    formData.append('file', file);
    formData.append('role', role);
    formData.append('document', documentName);
    formData.append('project_id', selectedProjectId);

    try {
      const { data } = await api.post('/documents', formData);
      setUploadedDocs((previous) => [...previous, data]);
      setFiles((previous) => ({ ...previous, [documentName]: null }));
      setError('');
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const handleDelete = async (documentId) => {
    try {
      await api.delete(`/documents/${documentId}`);
      setUploadedDocs((previous) => previous.filter((doc) => doc.id !== documentId));
      setError('');
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const openDocument = async (documentId, disposition) => {
    try {
      const { data } = await api.get(
        `/documents/${documentId}/signed-url`,
        { params: { disposition } }
      );
      const apiOrigin = new URL(api.defaults.baseURL, window.location.origin).origin;
      window.location.assign(new URL(data.url, apiOrigin).toString());
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const currentDocuments = DOCUMENT_CATEGORIES[user.role === 'Owner' ? role : user.role] || [];

  return (
    <div className="documents-container">
      <div className="documents-header">
        <div className="header-left">
          <Link to="/dashboard" className="dashboard-link-doc">
            <FaHome className="dashboard-icon-doc" />
            Dashboard
          </Link>
          <h1 className="documents-title">Documents Management</h1>
        </div>
        {user.role === 'Owner' ? (
          <div className="role-tabs">
            {Object.keys(DOCUMENT_CATEGORIES).map((category) => (
              <button
                key={category}
                className={`role-tab ${role === category ? 'active' : ''}`}
                onClick={() => setRole(category)}
                type="button"
              >
                {category}
              </button>
            ))}
          </div>
        ) : (
          <div className="role-tabs">
            <span className="role-tab active">{user.role}</span>
          </div>
        )}
      </div>

      <div className="documents-content">
        <label className="project-selector">
          Project
          <select
            value={selectedProjectId}
            onChange={(event) => {
              setSelectedProjectId(event.target.value);
              setFiles({});
            }}
            disabled={!projects.length}
          >
            {projects.length ? (
              projects.map((project) => (
                <option key={project.project_id} value={project.project_id}>
                  {project.project_name}
                </option>
              ))
            ) : (
              <option value="">No projects available</option>
            )}
          </select>
        </label>

        {error && <p className="documents-error" role="alert">{error}</p>}
        {!projects.length ? (
          <p className="no-documents">Create a project before uploading documents.</p>
        ) : (
          <div className="documents-list">
            {currentDocuments.map((documentName) => {
              const uploadedDoc = uploadedDocs.find(
                (doc) => doc.document_name === documentName && doc.role === role
              );
              const selectedFile = files[documentName];

              return (
                <div className="document-card" key={documentName}>
                  <div className="document-info">
                    <FaFileAlt className="document-icon" />
                    <div>
                      <h3 className="document-name">{documentName}</h3>
                      {uploadedDoc ? (
                        <>
                          <span className="document-status uploaded">Uploaded</span>
                          <span className="file-name">{uploadedDoc.original_filename}</span>
                        </>
                      ) : (
                        <span className="document-status missing">Not Uploaded</span>
                      )}
                    </div>
                  </div>

                  <div className="document-actions">
                    <div className="file-input-container">
                      <label className="file-input-label">
                        <input
                          key={uploadedDoc ? `uploaded-${uploadedDoc.id}` : `${selectedProjectId}-${documentName}`}
                          type="file"
                          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                          onChange={(event) => handleFileChange(documentName, event)}
                          className="file-input"
                          disabled={!!uploadedDoc}
                        />
                        <span className={`file-input-button ${uploadedDoc ? 'disabled' : ''}`}>
                          {uploadedDoc ? 'File Uploaded' : 'Choose File'}
                        </span>
                      </label>
                      {selectedFile && <span className="file-name">{selectedFile.name}</span>}
                    </div>

                    <button
                      className="btn btn-upload"
                      onClick={() => handleUpload(documentName)}
                      disabled={!selectedFile || !!uploadedDoc}
                      type="button"
                    >
                      <FaUpload /> Upload
                    </button>

                    {uploadedDoc && (
                      <>
                        <button
                          className="btn btn-view"
                          onClick={() => openDocument(uploadedDoc.id, 'inline')}
                          type="button"
                        >
                          <FaEye /> View
                        </button>
                        <button
                          className="btn btn-view"
                          onClick={() => openDocument(uploadedDoc.id, 'attachment')}
                          type="button"
                        >
                          <FaDownload /> Download
                        </button>
                        <button
                          className="btn btn-delete"
                          onClick={() => handleDelete(uploadedDoc.id)}
                          type="button"
                        >
                          <FaTrash /> Delete
                        </button>
                      </>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

export default Documents;
