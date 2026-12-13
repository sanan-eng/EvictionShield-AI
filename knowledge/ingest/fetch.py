"""Conservative public-source fetcher; no automatic redirects."""

import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser


class NoRedirect(HTTPRedirectHandler):
    """Require redirects to be explicitly curated."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Fetcher:
    """Sequential HTTPS requests with fail-closed robots checks."""

    def __init__(self, domains: set[str], delay: float = 2.0):
        self.domains = domains
        self.delay = max(1.0, delay)
        self.last = 0.0
        self.agent = "EvictionShieldAI"
        self.opener = build_opener(NoRedirect())
        self.robots: dict[str, RobotFileParser] = {}

    def _read(self, url: str, delay: float) -> bytes:
        p = urlsplit(url)
        if (
            p.scheme != "https"
            or p.hostname not in self.domains
            or p.username
            or p.password
            or p.port not in (None, 443)
        ):
            raise ValueError("URL outside HTTPS allowlist")
        time.sleep(max(0, delay - (time.monotonic() - self.last)))
        try:
            with self.opener.open(
                Request(url, headers={"User-Agent": self.agent}), timeout=20
            ) as response:
                data = response.read(20_000_001)
                if len(data) > 20_000_000:
                    raise ValueError("Source exceeds size limit")
                return data
        finally:
            self.last = time.monotonic()

    def fetch(self, url: str) -> bytes:
        """Check robots before fetching; errors stop ingestion."""
        p = urlsplit(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self.robots:
            robot = RobotFileParser()
            try:
                robots = self._read(origin + "/robots.txt", self.delay)
            except HTTPError as exc:
                if exc.code != 404:
                    raise
                # An explicit missing robots file means no published restrictions.
                robots = b"User-agent: *\nDisallow:"
            robot.parse(robots.decode("utf-8").splitlines())
            self.robots[origin] = robot
        robot = self.robots[origin]
        if not robot.can_fetch(self.agent, url):
            raise PermissionError("robots.txt disallows source")
        rate = robot.request_rate(self.agent)
        delay = max(
            self.delay,
            robot.crawl_delay(self.agent) or 0,
            rate.seconds / rate.requests if rate else 0,
        )
        return self._read(url, delay)
