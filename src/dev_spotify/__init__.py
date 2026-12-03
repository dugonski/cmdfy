from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("dev-spotify")
except PackageNotFoundError:  # rodando direto do código, sem instalar
    __version__ = "0.0.0"
