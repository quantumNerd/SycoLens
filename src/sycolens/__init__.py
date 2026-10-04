"""SycoLens: construct experiments, ingest responses, and estimate paired effects."""

__version__ = "0.1.0"
PROTOCOL_VERSION = "sycolens-v2.1"

from .records import (RunSpec, make_manifest, make_results, record_error,
                      record_response, read_json, write_json)

__all__ = ["PROTOCOL_VERSION", "RunSpec", "make_manifest", "make_results",
           "record_error", "record_response", "read_json", "write_json"]
