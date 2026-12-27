import os
import time
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

# Load credentials and settings from environment variables (set these in Render)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
YOUTUBE_VIDEO_ID = os.environ.get("YOUTUBE_VIDEO_ID")
YOUTUBE_CLIENT_ID = os.environ.get("YOUTUBE_CLIENT_ID")
YOUTUBE_CLIENT_SECRET = os.environ.get("YOUTUBE_CLIENT_SECRET")
YOUTUBE_REFRESH_TOKEN = os.environ.get("YOUTUBE_REFRESH_TOKEN")

# How often to check for new comments (in seconds)
CHECK_INTERVAL = int(os.environ.get("CHECK_INTERVAL", "300"))

# Initialize Gemini client
gemini_client = genai.Client(api_key=GEMINI_API_KEY)

def get_youtube_service():
    """Authenticate with YouTube using OAuth2 refresh token."""
    creds = Credentials(
        token=None,
        refresh_token=YOUTUBE_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YOUTUBE_CLIENT_ID,
        client_secret=YOUTUBE_CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/youtube.force-ssl"],
    )
    return build("youtube", "v3", credentials=creds)

def generate_reply(comment_text: str) -> str:
    """Draft a reply to a YouTube comment using Gemini."""
    prompt = (
        "Write a brief, friendly, and helpful reply to this YouTube comment. "
        "Keep it natural and under 2 sentences.\n\n"
        f"Comment: {comment_text}"
    )
    response = gemini_client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    return response.text.strip()

def check_and_reply(youtube, video_id: str):
    """Fetch top-level comments and reply to any that don't have a reply yet."""
    request = youtube.commentThreads().list(
        part="snippet,replies",
        videoId=video_id,
        maxResults=20,
        order="time",
    )
    response = request.execute()

    for item in response.get("items", []):
        top_comment = item["snippet"]["topLevelComment"]
        comment_id = top_comment["id"]
        comment_text = top_comment["snippet"]["textOriginal"]
        reply_count = item["snippet"]["totalReplyCount"]

        if reply_count == 0:
            print(f"New comment found: {comment_text}")
            reply_text = generate_reply(comment_text)
            print(f"Posting reply: {reply_text}")

            youtube.comments().insert(
                part="snippet",
                body={
                    "snippet": {
                        "parentId": comment_id,
                        "textOriginal": reply_text,
                    }
                },
            ).execute()

def main():
    if not all([GEMINI_API_KEY, YOUTUBE_VIDEO_ID, YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN]):
        raise ValueError("Missing one or more required environment variables.")

    youtube = get_youtube_service()
    print(f"Monitoring comments on video {YOUTUBE_VIDEO_ID}...")

    while True:
        try:
            check_and_reply(youtube, YOUTUBE_VIDEO_ID)
        except Exception as e:
            print(f"Error: {e}")
        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
