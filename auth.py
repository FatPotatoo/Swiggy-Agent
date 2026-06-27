import hashlib
import base64
import secrets
import requests
import webbrowser
import os
from urllib.parse import urlencode, urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
from dotenv import load_dotenv, set_key

load_dotenv()

SWIGGY_BASE = "https://mcp.swiggy.com"
REDIRECT_URI = "http://localhost:8080/callback"
SCOPES = "mcp:tools mcp:resources mcp:prompts"
ENV_FILE = ".env"


def register_client():
    print("Registering app with Swiggy...")
    response = requests.post(
        f"{SWIGGY_BASE}/auth/register",
        json={
            "redirect_uris": [REDIRECT_URI],
            "client_name": "Swiggy Food Agent",
            "grant_types": ["authorization_code"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
            "scope": SCOPES,
        }
    )
    response.raise_for_status()
    client_id = response.json()["client_id"]
    print(f"Registered! client_id: {client_id}")
    return client_id


def generate_pkce():
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode().rstrip("=")
    return code_verifier, code_challenge


auth_code = None

class CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global auth_code
        params = parse_qs(urlparse(self.path).query)
        auth_code = params.get("code", [None])[0]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Login successful! You can close this tab.")

    def log_message(self, format, *args):
        pass


def exchange_code(code, client_id, code_verifier):
    print("Exchanging code for access token...")
    response = requests.post(
        f"{SWIGGY_BASE}/auth/token",
        json={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "code_verifier": code_verifier,
        }
    )
    response.raise_for_status()
    return response.json()["access_token"]


def main():
    client_id = os.getenv("SWIGGY_CLIENT_ID")
    if not client_id:
        client_id = register_client()
        set_key(ENV_FILE, "SWIGGY_CLIENT_ID", client_id)
    else:
        print(f"Using existing client_id from .env")

    code_verifier, code_challenge = generate_pkce()

    auth_url = f"{SWIGGY_BASE}/auth/authorize?" + urlencode({
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "scope": SCOPES,
        "state": secrets.token_urlsafe(16),
    })

    print("\nOpening your browser for Swiggy login...")
    print(f"If it doesn't open automatically, paste this URL in your browser:\n{auth_url}\n")
    webbrowser.open(auth_url)

    print("Waiting for you to log in with your Swiggy phone number + OTP...")
    server = HTTPServer(("localhost", 8080), CallbackHandler)
    server.handle_request()

    if not auth_code:
        print("Error: No auth code received. Please try again.")
        return

    access_token = exchange_code(auth_code, client_id, code_verifier)
    set_key(ENV_FILE, "SWIGGY_ACCESS_TOKEN", access_token)
    print("\nSuccess! Access token saved to .env")
    print("Token is valid for 5 days. Run this script again to refresh it.")


if __name__ == "__main__":
    main()
