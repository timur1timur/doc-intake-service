from enum import Enum


class DocumentStatus(str, Enum):
    published = "published"
    draft = "draft"
    archived = "archived"
    unknown = "unknown"

