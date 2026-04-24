from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from http import cookies
from typing import Any, Callable
from urllib.parse import parse_qs


Handler = Callable[["Request"], "Response"]


@dataclass
class Request:
    environ: dict[str, Any]
    method: str = field(init=False)
    path: str = field(init=False)
    query: dict[str, list[str]] = field(init=False)
    headers: dict[str, str] = field(init=False)
    cookies: dict[str, str] = field(init=False)
    body: bytes = field(default=b"", init=False)
    form: dict[str, str] = field(default_factory=dict, init=False)
    json: dict[str, Any] | None = field(default=None, init=False)
    session: dict[str, Any] = field(default_factory=dict, init=False)
    user: dict[str, Any] | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.method = self.environ.get("REQUEST_METHOD", "GET").upper()
        self.path = self.environ.get("PATH_INFO", "/") or "/"
        self.query = parse_qs(self.environ.get("QUERY_STRING", ""), keep_blank_values=True)
        self.headers = {
            "content-type": self.environ.get("CONTENT_TYPE", ""),
            "x-requested-with": self.environ.get("HTTP_X_REQUESTED_WITH", ""),
        }
        raw_cookie = self.environ.get("HTTP_COOKIE", "")
        parsed = cookies.SimpleCookie()
        parsed.load(raw_cookie)
        self.cookies = {key: morsel.value for key, morsel in parsed.items()}

    def read_body(self) -> None:
        if self.body:
            return
        length = int(self.environ.get("CONTENT_LENGTH", "0") or "0")
        self.body = self.environ["wsgi.input"].read(length) if length else b""
        if not self.body:
            return
        content_type = self.headers.get("content-type", "")
        if "application/json" in content_type:
            self.json = json.loads(self.body.decode("utf-8"))
        else:
            parsed = parse_qs(self.body.decode("utf-8"), keep_blank_values=True)
            self.form = {key: values[0] for key, values in parsed.items()}

    def input(self, name: str, default: str = "") -> str:
        if self.method in {"POST", "PUT", "PATCH"} and not self.form and self.json is None:
            self.read_body()
        if self.json is not None:
            value = self.json.get(name, default)
            return str(value) if value is not None else default
        return self.form.get(name, default)

    def query_value(self, name: str, default: str = "") -> str:
        values = self.query.get(name)
        return values[0] if values else default

    @property
    def is_ajax(self) -> bool:
        return self.headers.get("x-requested-with") == "XMLHttpRequest"


@dataclass
class Response:
    body: bytes
    status: str = "200 OK"
    headers: list[tuple[str, str]] = field(default_factory=list)

    @classmethod
    def html(cls, text: str, status: str = "200 OK") -> "Response":
        return cls(
            body=text.encode("utf-8"),
            status=status,
            headers=[("Content-Type", "text/html; charset=utf-8")],
        )

    @classmethod
    def json(cls, data: Any, status: str = "200 OK") -> "Response":
        return cls(
            body=json.dumps(data, ensure_ascii=False).encode("utf-8"),
            status=status,
            headers=[("Content-Type", "application/json; charset=utf-8")],
        )

    @classmethod
    def redirect(cls, location: str) -> "Response":
        return cls(body=b"", status="302 Found", headers=[("Location", location)])


class Router:
    def __init__(self) -> None:
        self.routes: list[tuple[str, str, Handler]] = []

    def add(self, method: str, path: str, handler: Handler) -> None:
        self.routes.append((method.upper(), path, handler))

    def match(self, method: str, path: str) -> Handler | None:
        for route_method, route_path, handler in self.routes:
            if route_method == method and route_path == path:
                return handler
        return None


def static_response(root: str, path: str) -> Response | None:
    if not path.startswith("/static/"):
        return None
    relative = path.removeprefix("/static/").replace("/", os.sep)
    file_path = os.path.join(root, "static", relative)
    if not os.path.isfile(file_path):
        return Response.html("<h1>404</h1>", status="404 Not Found")
    with open(file_path, "rb") as handle:
        body = handle.read()
    content_type = "text/plain; charset=utf-8"
    if file_path.endswith(".css"):
        content_type = "text/css; charset=utf-8"
    elif file_path.endswith(".js"):
        content_type = "application/javascript; charset=utf-8"
    elif file_path.endswith(".png"):
        content_type = "image/png"
    return Response(body=body, headers=[("Content-Type", content_type)])
