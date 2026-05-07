from app.llm.client import MockReadingCoachLLM
from app.main import create_app, run_embedded_server
from app.services.archive_storage import ArchiveStorage
from app.services.reading_service import ReadingService
from app.services.trace_storage import TraceStorage
from app.utils.tracing import SessionTraceWriter

local_config = {
    'storage': {
        'backend': 'local',
        'local_dir': 'runtime/preview-storage',
    }
}
service = ReadingService(
    llm=MockReadingCoachLLM(),
    archive_storage=ArchiveStorage(local_config),
    trace_writer=SessionTraceWriter(trace_storage=TraceStorage(local_config)),
)

service.chat(
    thread_id='preview-thread-1',
    message='我在读《瓦尔登湖》，现在最想抓住的是梭罗把生活压到最简之后，到底换来了什么自由。',
    book_title='瓦尔登湖',
    author='梭罗',
    request_id='preview-1',
)
service.chat(
    thread_id='preview-thread-1',
    message='如果把这种自由翻译到今天的生活里，我想把注意力放回每天真正重要的两件事。',
    book_title='瓦尔登湖',
    author='梭罗',
    request_id='preview-2',
)
service.archive_current_thread(
    thread_id='preview-thread-1',
    book_title='瓦尔登湖',
    author='梭罗',
    request_id='preview-archive-1',
)
service.chat(
    thread_id='preview-thread-2',
    message='我在读《太白金星有点烦》，更在意人物动机和幽默背后的现实感。',
    book_title='太白金星有点烦',
    author='马伯庸',
    request_id='preview-3',
)
service.chat(
    thread_id='preview-thread-2',
    message='这本书提醒我，真正的疲惫很多时候来自角色期待，而不是任务本身。',
    book_title='太白金星有点烦',
    author='马伯庸',
    request_id='preview-4',
)
service.archive_current_thread(
    thread_id='preview-thread-2',
    book_title='太白金星有点烦',
    author='马伯庸',
    request_id='preview-archive-2',
)

app = create_app(service=service, auth_enabled=False)

if __name__ == '__main__':
    run_embedded_server(app, host='127.0.0.1', port=8021)
