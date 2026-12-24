from functools import wraps

from flask import g, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from .models import User, db


def roles_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        @jwt_required()
        def wrapped(*args, **kwargs):
            identity = get_jwt_identity()
            user = db.session.get(User, int(identity))
            if user is None or not user.is_active:
                return jsonify({"error": "Authentication required"}), 401
            if allowed_roles and user.role not in allowed_roles:
                return jsonify({"error": "You do not have permission to perform this action"}), 403
            g.current_user = user
            return view(*args, **kwargs)

        return wrapped

    return decorator


def current_user():
    return g.current_user
