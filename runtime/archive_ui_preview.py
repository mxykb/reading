from app.auth import hash_password
from app.llm.client import MockReadingCoachLLM
from app.main import create_app, run_embedded_server
from app.services.reading_service import ReadingService

app = create_app(
    service=ReadingService(llm=MockReadingCoachLLM()),
    auth_enabled=True,
    auth_password_hash=hash_password('test-pass', salt=b'0123456789abcdef'),
    auth_session_secret='test-session-secret',
    admin_password_hash=hash_password('admin-pass', salt=b'admin-reading-26'),
)

if __name__ == '__main__':
    run_embedded_server(app, host='127.0.0.1', port=8018)
