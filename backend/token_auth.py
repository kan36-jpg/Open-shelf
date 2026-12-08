import json
import uuid
from functools import wraps

import jwt
from flask import g, jsonify, request

ISSUER = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_iyrfgs5G4"
CLIENT_ID = "7ujoakbhmp92j5t5fgdpdtj1e8"

with open("/etc/open-shelf/cognito-jwks.json") as source:
    JWKS = json.load(source)

KEYS = {
    key["kid"]: jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
    for key in JWKS["keys"]
    if key.get("kty") == "RSA" and key.get("use") == "sig"
}

def require_login(handler):
    @wraps(handler)
    def protected(*args, **kwargs):
        authorization = request.headers.get("Authorization", "").split()
        if len(authorization) != 2 or authorization[0].lower() != "bearer":
            return jsonify(error="Sign in required."), 401
        token = authorization[1]
        if len(token) > 16384:
            return jsonify(error="Invalid access token."), 401
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256":
                raise jwt.InvalidTokenError()
            key = KEYS.get(header.get("kid"))
            if key is None:
                raise jwt.InvalidTokenError()
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=ISSUER,
                options={
                    "verify_aud": False,
                    "require": ["exp", "iss", "sub", "client_id", "token_use"]
                }
            )
            if claims["client_id"] != CLIENT_ID:
                raise jwt.InvalidTokenError()
            if claims["token_use"] != "access":
                raise jwt.InvalidTokenError()
            g.user_sub = str(uuid.UUID(claims["sub"]))
        except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
            return jsonify(error="Invalid or expired access token."), 401
        return handler(*args, **kwargs)
    return protected
