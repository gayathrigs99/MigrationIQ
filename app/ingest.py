"""Load the knowledge base into ChromaDB. Run from app/: python ingest.py"""

import logging

from core.config import get_settings
from core.container import create_rag_service

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    count = create_rag_service(settings).ingest_directory(
        settings.knowledge_base_directory
    )
    logger.info("Ingested %d chunks from %s", count, settings.knowledge_base_directory)


if __name__ == "__main__":
    main()
