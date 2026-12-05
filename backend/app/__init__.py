

from importlib.metadata import PackageNotFoundError, version as _pkg_version

try:
    __version__ = _pkg_version("mai-brain-backend")
except PackageNotFoundError:  # 소스에서 직접 실행할 때
    __version__ = "0.0.0+dev"
