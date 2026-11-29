import unittest
from unittest.mock import Mock, patch

from dsh.tools.base import ToolResult, ToolSpec
from dsh.tools.registry import ToolRegistry
from dsh.tools.web_fetch import fetch
from dsh.tools.web_search import search


def _response(text="", content=None, url="https://example.com"):
    response = Mock()
    response.text = text
    response.content = content if content is not None else text.encode("utf-8")
    response.url = url
    response.encoding = "utf-8"
    response.raise_for_status = Mock()
    return response


class ToolTests(unittest.TestCase):
    def test_search_parses_duckduckgo_html(self):
        html = """
        <div class="result">
          <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpage">Example Page</a>
          <a class="result__snippet">A useful snippet</a>
        </div>
        """
        with patch("dsh.tools.web_search.requests.get", return_value=_response(html)):
            result = search("example", limit=3)
        self.assertTrue(result.ok)
        self.assertEqual(result.data["results"][0]["url"], "https://example.com/page")
        self.assertIn("Example Page", result.content)

    def test_search_reports_empty_results(self):
        with patch("dsh.tools.web_search.requests.get", return_value=_response("<html></html>")):
            result = search("nothing")
        self.assertFalse(result.ok)

    def test_search_falls_back_to_bing(self):
        bing_html = """
        <li class="b_algo"><h2><a href="https://example.org/a">Bing Title</a></h2>
        <div class="b_caption"><p>Bing snippet</p></div></li>
        """
        responses = [_response("<html></html>"), _response(bing_html)]
        with patch("dsh.tools.web_search.requests.get", side_effect=responses):
            result = search("fallback")
        self.assertTrue(result.ok)
        self.assertEqual(result.data["engine"], "bing")
        self.assertEqual(result.data["results"][0]["url"], "https://example.org/a")

    def test_search_merges_backends_and_dedupes(self):
        ddg_html = """
        <div class="result">
          <a class="result__a" href="https://example.com/page">DDG Page</a>
          <a class="result__snippet">from ddg</a>
        </div>
        """
        bing_html = """
        <li class="b_algo"><h2><a href="https://example.com/page">Same Page</a></h2>
        <div class="b_caption"><p>duplicate</p></div></li>
        <li class="b_algo"><h2><a href="https://example.org/b">Bing Page</a></h2>
        <div class="b_caption"><p>from bing</p></div></li>
        """
        responses = [_response(ddg_html), _response(bing_html)]
        with patch("dsh.tools.web_search.requests.get", side_effect=responses):
            result = search("fusion", limit=3)
        self.assertTrue(result.ok)
        self.assertEqual(result.data["engine"], "duckduckgo+bing")
        urls = [item["url"] for item in result.data["results"]]
        self.assertEqual(urls, ["https://example.com/page", "https://example.org/b"])
        sources = {item["source"] for item in result.data["results"]}
        self.assertEqual(sources, {"duckduckgo", "bing"})

    def test_fetch_extracts_text_and_drops_scripts(self):
        html = """
        <html><head><title>标题</title><style>x{}</style></head>
        <body><script>bad()</script><main>真实正文</main><footer>忽略</footer></body></html>
        """
        with patch("dsh.tools.web_fetch.requests.get", return_value=_response(html)):
            result = fetch("https://example.com/a", max_chars=1000)
        self.assertTrue(result.ok)
        self.assertIn("标题", result.content)
        self.assertIn("真实正文", result.content)
        self.assertNotIn("bad()", result.content)
        self.assertNotIn("忽略", result.content)

    def test_fetch_rejects_non_http_url(self):
        result = fetch("ftp://example.com")
        self.assertFalse(result.ok)

    def test_registry_handles_unknown_tool_and_bad_args(self):
        registry = ToolRegistry()
        registry.register(
            ToolSpec("echo", "echo text", {"type": "object"}, lambda text: ToolResult(True, text))
        )
        self.assertEqual(registry.schemas()[0]["function"]["name"], "echo")
        self.assertFalse(registry.call("missing", {}).ok)
        self.assertFalse(registry.call("echo", {"wrong": 1}).ok)
        self.assertEqual(registry.call("echo", {"text": "hi"}).content, "hi")


if __name__ == "__main__":
    unittest.main()
