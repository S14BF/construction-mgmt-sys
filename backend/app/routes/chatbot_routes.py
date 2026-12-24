import json
import logging
import os
from threading import Lock

from flask import Blueprint, jsonify, request

from ..security import roles_required

log = logging.getLogger(__name__)
chatbot_bp = Blueprint("chatbot", __name__)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATASET_PATH = os.path.join(BASE_DIR, "construction_dataset.json")

_resources = None
_load_attempted = False
_load_lock = Lock()


def _load_resources():
    with open(DATASET_PATH, "r", encoding="utf-8") as dataset_file:
        data = json.load(dataset_file)
    if not isinstance(data, list) or not data:
        raise ValueError("Chatbot dataset must contain at least one response")
    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("query"), str)
        or not isinstance(item.get("response"), str)
        for item in data
    ):
        raise ValueError("Chatbot dataset entries must have query and response text")

    from sentence_transformers import SentenceTransformer, util

    model = SentenceTransformer("all-MiniLM-L6-v2")
    queries = [item["query"] for item in data]
    query_embeddings = model.encode(queries, convert_to_tensor=True)
    keyword_responses = {
        item["query"].lower(): item["response"] for item in data
    }
    return model, util, data, query_embeddings, keyword_responses


def _get_resources():
    global _resources, _load_attempted
    if _load_attempted:
        return _resources

    with _load_lock:
        if _load_attempted:
            return _resources
        try:
            _resources = _load_resources()
        except (ImportError, OSError, RuntimeError, ValueError):
            log.exception("Chatbot model or dataset could not be loaded")
            _resources = None
        _load_attempted = True
    return _resources


@chatbot_bp.route("/")
@roles_required("Owner")
def home():
    return jsonify(
        {"message": "Welcome to Construction Chatbot! Ask me queries about construction."}
    )


@chatbot_bp.route("/chat", methods=["POST"])
@roles_required("Owner")
def chat():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    user_query = payload.get("query")
    if not isinstance(user_query, str) or not user_query.strip():
        return jsonify({"error": "A non-empty query is required"}), 400
    if len(user_query) > 2000:
        return jsonify({"error": "Query must be 2,000 characters or fewer"}), 400

    resources = _get_resources()
    if resources is None:
        return jsonify({"error": "Chatbot model is unavailable"}), 503

    model, util, data, query_embeddings, keyword_responses = resources
    normalized_query = user_query.strip().lower()
    try:
        query_embedding = model.encode(normalized_query, convert_to_tensor=True)
        similarities = util.cos_sim(query_embedding, query_embeddings)
        best_match_idx = similarities.argmax().item()
    except (OSError, RuntimeError, ValueError):
        log.exception("Chatbot inference failed")
        return jsonify({"error": "Chatbot model is unavailable"}), 503

    if similarities[0][best_match_idx] > 0.7:
        return jsonify({"response": data[best_match_idx]["response"]})

    for keyword, response in keyword_responses.items():
        if keyword in normalized_query:
            return jsonify({"response": response})

    return jsonify({"response": "Sorry, I didn't understand that. Can you rephrase?"})
