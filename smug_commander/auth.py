import os
from requests_oauthlib import OAuth1Session
from dotenv import load_dotenv, set_key

load_dotenv()

REQUEST_TOKEN_URL = "https://api.smugmug.com/services/oauth/1.0a/getRequestToken"
AUTHORIZE_URL = "https://api.smugmug.com/services/oauth/1.0a/authorize"
ACCESS_TOKEN_URL = "https://api.smugmug.com/services/oauth/1.0a/getAccessToken"

def get_auth_session():
    api_key = os.getenv("SMUGMUG_API_KEY")
    api_secret = os.getenv("SMUGMUG_API_SECRET")
    access_token = os.getenv("SMUGMUG_ACCESS_TOKEN")
    access_token_secret = os.getenv("SMUGMUG_ACCESS_TOKEN_SECRET")

    if not api_key or not api_secret:
        raise ValueError("SMUGMUG_API_KEY and SMUGMUG_API_SECRET must be set in .env")

    if access_token and access_token_secret:
        return OAuth1Session(api_key, client_secret=api_secret, 
                            resource_owner_key=access_token, 
                            resource_owner_secret=access_token_secret)
    return None

def authenticate():
    api_key = os.getenv("SMUGMUG_API_KEY")
    api_secret = os.getenv("SMUGMUG_API_SECRET")

    if not api_key or not api_secret:
        print("Please set SMUGMUG_API_KEY and SMUGMUG_API_SECRET in your .env file.")
        return

    oauth = OAuth1Session(api_key, client_secret=api_secret, callback_uri="oob")
    
    try:
        fetch_response = oauth.fetch_request_token(REQUEST_TOKEN_URL)
    except Exception as e:
        print(f"Error fetching request token: {e}")
        return

    resource_owner_key = fetch_response.get('oauth_token')
    resource_owner_secret = fetch_response.get('oauth_token_secret')

    authorization_url = oauth.authorization_url(AUTHORIZE_URL, Access="Full", Permissions="Modify")
    print(f"Please go here and authorize: {authorization_url}")

    verifier = input("Paste the verifier here: ")

    oauth = OAuth1Session(api_key,
                          client_secret=api_secret,
                          resource_owner_key=resource_owner_key,
                          resource_owner_secret=resource_owner_secret,
                          verifier=verifier)
    
    oauth_tokens = oauth.fetch_access_token(ACCESS_TOKEN_URL)

    set_key(".env", "SMUGMUG_ACCESS_TOKEN", oauth_tokens.get('oauth_token'))
    set_key(".env", "SMUGMUG_ACCESS_TOKEN_SECRET", oauth_tokens.get('oauth_token_secret'))
    print("Authentication successful! Tokens saved to .env")
