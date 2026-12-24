import PropTypes from "prop-types";
import { Link } from "react-router-dom";
import "./LegalPages.css";

function LegalPageLayout({ title, children }) {
  return (
    <main className="legal-page">
      <header>
        <Link to="/">Ease My Construction</Link>
        <nav aria-label="Legal pages">
          <Link to="/privacy">Privacy</Link>
          <Link to="/terms">Terms</Link>
        </nav>
      </header>
      <article>
        <p className="legal-draft">DRAFT — review and complete before launch</p>
        <h1>{title}</h1>
        {children}
      </article>
    </main>
  );
}

LegalPageLayout.propTypes = {
  title: PropTypes.string.isRequired,
  children: PropTypes.node.isRequired,
};

export function PrivacyPolicy() {
  return (
    <LegalPageLayout title="Privacy policy">
      <p>
        This draft is not legal advice. Before launch, replace the bracketed
        details, confirm the providers and retention periods, and have counsel
        review it for the places where you and your customers operate.
      </p>

      <h2>Who operates the service</h2>
      <p>
        The service is operated by [organization legal name] (“we”). For privacy
        questions, contact [privacy contact email] or [postal address].
      </p>

      <h2>Information in the service</h2>
      <p>
        The service stores account names and email addresses, company profiles,
        project and task details, meeting information, notifications, task
        templates, and documents uploaded by users. Cost-estimation requests and
        chatbot questions are processed by the application to return results.
      </p>

      <h2>How information is used</h2>
      <p>
        Information is used to authenticate users, operate company workspaces,
        show projects and schedules, store and retrieve authorized documents,
        provide cost estimates and chatbot responses, protect the service, and
        respond to support or legal requests.
      </p>

      <h2>Company workspaces and access</h2>
      <p>
        Workspaces are separated by company. Access is controlled by account
        roles. Company Owners can invite team members and can permanently delete
        their company workspace and its application data.
      </p>

      <h2>Files and service providers</h2>
      <p>
        Project documents are stored in the private object-storage account
        configured for the service. Hosting, database, object-storage, and
        security providers may process information to deliver the service.
        Identify the actual providers and their locations here before launch.
        The chatbot model is downloaded by the server from Hugging Face when it
        is first needed; chatbot inference runs on the application server.
      </p>

      <h2>Cookies, logs, and security</h2>
      <p>
        The web app uses secure, httpOnly authentication cookies and CSRF
        protection. Operational logs are used to diagnose service errors and
        should not contain document contents or passwords. No online service
        can promise perfect security; users should only upload information they
        are authorized to share.
      </p>

      <h2>Retention and deletion</h2>
      <p>
        Account and workspace information is retained while the workspace is
        active. An Owner can request deletion from Company Settings, which
        removes the company’s application records and stored project documents.
        Backups may retain deleted data until the configured backup retention
        period expires. If object versioning is enabled, older file versions may
        also remain until their retention expires: [state the retention period
        and deletion schedule].
        Specify any additional retention required by law here.
      </p>

      <h2>Your choices and rights</h2>
      <p>
        Depending on your location, you may have rights to access, correct,
        export, restrict, or delete personal information. Contact [privacy
        contact email] to make a request or raise a concern. Add the applicable
        regulator and response process before launch.
      </p>

      <h2>Changes and applicable details</h2>
      <p>
        Effective date: [date]. Governing privacy laws and the responsible
        controller: [complete after legal review].
      </p>
    </LegalPageLayout>
  );
}

export function TermsOfService() {
  return (
    <LegalPageLayout title="Terms of service">
      <p>
        This draft is not legal advice. The operator, contact information,
        governing law, and any required consumer or business terms must be
        completed and reviewed before launch.
      </p>

      <h2>Accounts and company workspaces</h2>
      <p>
        A person creating a company workspace must be authorized to act for that
        company. Users must keep their credentials secure, provide accurate
        account information, and use only the permissions assigned to them.
        Owners are responsible for managing invitations and removing access when
        it is no longer appropriate.
      </p>

      <h2>Customer content</h2>
      <p>
        You remain responsible for the projects, meeting details, and documents
        submitted to the service. You must have the rights and permissions
        needed to upload and share that content. Do not upload unlawful content,
        malware, or information you are not authorized to disclose. Supported
        document uploads are limited to PDF, JPG, and PNG files up to 10 MiB.
      </p>

      <h2>Cost estimates and chatbot</h2>
      <p>
        Cost estimates are indicative only, based on synthetic data, and are not
        quotations, bids, professional advice, or a guarantee of actual costs.
        Verify all assumptions with qualified construction professionals. The
        chatbot provides general informational responses and should not be
        relied on for engineering, safety, legal, or financial decisions.
      </p>

      <h2>Availability and third parties</h2>
      <p>
        The service depends on hosting, database, and private file-storage
        providers and may be unavailable during maintenance or provider
        incidents. Provider terms may also apply. The service is provided
        without a service-level commitment unless a separate written agreement
        says otherwise.
      </p>

      <h2>Suspension and deletion</h2>
      <p>
        [Organization legal name] may restrict access when reasonably needed to
        protect the service, comply with law, or address a material breach.
        Company Owners can permanently delete their workspace from Company
        Settings. Deleted data may remain in protected backups until the
        published backup retention period expires.
      </p>

      <h2>Disclaimers and liability</h2>
      <p>
        To the extent permitted by applicable law, the service is provided “as
        is” and without warranties not expressly stated in a written agreement.
        Complete the applicable limitations, mandatory consumer protections,
        governing law, and dispute process with qualified counsel; do not
        publish this draft as final terms.
      </p>

      <h2>Contact and effective date</h2>
      <p>
        Operator: [organization legal name]. Contact: [support email and postal
        address]. Effective date: [date].
      </p>
    </LegalPageLayout>
  );
}

export function CompanyDeletionComplete() {
  return (
    <LegalPageLayout title="Company data deleted">
      <p>
        The company workspace and its active application data have been deleted.
        Backup copies or retained object versions may remain until their
        configured retention periods expire. You have been signed out.
      </p>
      <p><Link to="/">Return to the home page</Link></p>
    </LegalPageLayout>
  );
}
