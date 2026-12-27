# -*- coding: utf-8 -*-
"""91Porn 播放源（蜂蜜 / FongMi 标准 Python Spider）。

配置示例（与本文件放在同一目录）：
{
  "sites": [{
    "key": "91porn",
    "name": "91Porn",
    "type": 3,
    "api": "./91porn.py",
    "searchable": 1,
    "quickSearch": 0,
    "filterable": 0,
    "ext": {"host": "https://www.91porn.co"}
  }]
}

换镜像域名只改 ext.host。需在蜂蜜 App 的模块页安装 Python 模块。
本源只解析站点公开页面，不绕过游客观看次数、登录或付费限制。
"""

import html
import json
import re
from urllib.parse import quote, unquote, urljoin, urlsplit

from base.spider import Spider as BaseSpider

REQUEST_TIMEOUT_MS = 15000
DEFAULT_HOST = "https://www.91porn.co"
CLASSES = (
    ("rf", "最近加精"),
    ("ori", "91原创"),
    ("hot", "当前最热"),
    ("top", "本月最热"),
    ("long", "10分钟以上"),
    ("longer", "20分钟以上"),
    ("tf", "本月收藏"),
    ("mf", "收藏最多"),
    ("hd", "高清"),
    ("md", "本月讨论"),
)


class Spider(BaseSpider):
    def init(self, extend=""):
        # 蜂蜜标准：init 收到原始 ext 字符串，JSON 需自行解析。
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("http"):
                options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                except json.JSONDecodeError:
                    parsed = {}
                if isinstance(parsed, dict):
                    options = parsed
        self.options = options
        host = str(options.get("host") or options.get("url") or DEFAULT_HOST).strip()
        self.host = host.rstrip("/") if host.startswith("http") else DEFAULT_HOST

        user_agent = ""
        try:
            user_agent = str(self.net.getUserAgent() or "")
        except Exception:
            pass
        self.headers = {
            "User-Agent": user_agent or (
                "Mozilla/5.0 (Linux; Android 13; Pixel 7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Mobile Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.host + "/",
        }

    def destroy(self):
        self.options = {}

    # ---------- 网络（蜂蜜标准：self.net.req） ----------
    def _get(self, url):
        response = self.net.req(url, {
            "headers": self.headers,
            "timeout": REQUEST_TIMEOUT_MS,
            "callTimeout": REQUEST_TIMEOUT_MS,
        })
        if not isinstance(response, dict) or response.get("error"):
            return ""
        code = response.get("code") or 0
        if not 200 <= code < 300:
            return ""
        content = response.get("content") or ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content)

    @staticmethod
    def _clean(text):
        return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()

    def _abs(self, url):
        return urljoin(self.host + "/", html.unescape(str(url or "")).strip())

    # ---------- 列表解析 ----------
    def _parse_list(self, page_html):
        videos = []
        seen = set()
        pattern = re.compile(
            r"""href=["']([^"']*view_video\.php\?[^"']*?viewkey=([A-Za-z0-9]+)[^"']*)["']""",
            re.I,
        )
        matches = list(pattern.finditer(page_html or ""))
        for i, match in enumerate(matches):
            viewkey = match.group(2)
            if viewkey in seen:
                continue
            seen.add(viewkey)
            end = matches[i + 1].start() if i + 1 < len(matches) else match.start() + 3000
            chunk = page_html[match.start():min(end, match.start() + 3000)]

            title = ""
            m = re.search(
                r"""class=["'][^"']*video-title[^"']*["'][^>]*>(.*?)</""",
                chunk, re.I | re.S,
            )
            if m:
                title = self._clean(m.group(1))
            if not title:
                m = re.search(r"""title=["']([^"']+)["']""", chunk, re.I)
                title = self._clean(m.group(1)) if m else viewkey

            pic = ""
            m = re.search(r"""<img[^>]+(?:data-src|src)=["']([^"']+)["']""", chunk, re.I)
            if m:
                pic = self._abs(m.group(1))

            remarks = ""
            m = re.search(
                r"""class=["'][^"']*duration[^"']*["'][^>]*>(.*?)</""",
                chunk, re.I | re.S,
            )
            if m:
                remarks = self._clean(m.group(1))

            videos.append({
                "vod_id": "%s/view_video.php?viewkey=%s" % (self.host, viewkey),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": 1.78},
            })
        return videos

    # ---------- 蜂蜜标准入口 ----------
    def homeContent(self, filter):
        return {
            "class": [
                {"type_id": type_id, "type_name": type_name}
                for type_id, type_name in CLASSES
            ],
        }

    def homeVideoContent(self):
        url = "%s/v.php?category=rf&viewtype=basic&page=1" % self.host
        return {"list": self._parse_list(self._get(url))}

    def categoryContent(self, tid, pg, filter, extend):
        url = "%s/v.php?category=%s&viewtype=basic&page=%s" % (
            self.host, quote(str(tid)), pg,
        )
        # pagecount=0 表示总页数未知，App 仍可继续加载下一页。
        return {"list": self._parse_list(self._get(url)), "pagecount": 0}

    def searchContent(self, key, quick, pg="1"):
        url = (
            "%s/search_result.php?search_id=%s"
            "&search_type=search_videos&page=%s"
        ) % (self.host, quote(str(key)), pg)
        return {"list": self._parse_list(self._get(url)), "pagecount": 0}

    def detailContent(self, ids):
        # 按输入 ID 的顺序逐个返回，保留重复 ID。
        return {"list": [self._detail(str(video_id)) for video_id in ids]}

    def _detail(self, detail_url):
        if not detail_url.startswith("http"):
            detail_url = self._abs(detail_url)
        page_html = self._get(detail_url)

        title = ""
        m = re.search(
            r"""<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)["']""",
            page_html, re.I,
        ) or re.search(r"<h4[^>]*>(.*?)</h4>", page_html, re.I | re.S) \
            or re.search(r"<title>(.*?)</title>", page_html, re.I | re.S)
        if m:
            title = self._clean(m.group(1))

        pic = ""
        m = re.search(
            r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)["']""",
            page_html, re.I,
        ) or re.search(r"""poster=["']([^"']+)["']""", page_html, re.I)
        if m:
            pic = self._abs(m.group(1))

        remarks = ""
        m = re.search(r"时长[:：]?\s*(?:</span>)?\s*(\d+:\d+(?::\d+)?)", page_html)
        if m:
            remarks = m.group(1)

        content = ""
        if "只可观看" in page_html and "strencode2" not in page_html:
            content = "站点提示游客观看次数可能已达上限，请稍后再试或在站点登录后观看。"

        return {
            "vod_id": detail_url,
            "vod_name": title or "91Porn",
            "vod_pic": pic,
            "vod_remarks": remarks,
            "vod_content": content,
            "vod_play_from": "91Porn",
            # 集数 ID 用详情页地址，播放时再提取直链，避免直链过期。
            "vod_play_url": "播放$%s" % detail_url,
            "style": {"type": "rect", "ratio": 1.78},
        }

    # ---------- 播放解析 ----------
    @staticmethod
    def _extract_play_url(page_html):
        # 详情页播放器代码形如 document.write(strencode2("%3Csource%20src='...'"))
        m = re.search(r'''strencode2\(\s*"([^"]+)"\s*\)''', page_html or "") \
            or re.search(r"""strencode2\(\s*'([^']+)'\s*\)""", page_html or "")
        if m:
            decoded = unquote(m.group(1))
            s = re.search(r"""src=["']([^"']+)["']""", decoded, re.I)
            if s:
                return html.unescape(s.group(1))

        m = re.search(
            r"""<(?:source|video)[^>]+src=["']([^"']+)["']""",
            page_html or "", re.I,
        )
        if m:
            return html.unescape(m.group(1))

        m = re.search(
            r"""https?://[^"'\s<>]+\.(?:m3u8|mp4)(?:\?[^"'\s<>]*)?""",
            page_html or "", re.I,
        )
        return html.unescape(m.group(0)) if m else ""

    def playerContent(self, flag, id, vipFlags):
        play_id = str(id or "")
        if self.isVideoFormat(play_id):
            return self._play_result(play_id)
        detail_url = play_id if play_id.startswith("http") else self._abs(play_id)
        play_url = self._extract_play_url(self._get(detail_url))
        if play_url:
            return self._play_result(self._abs(play_url))
        # 没提取到直链时交给 App 嗅探详情页。
        return {"parse": 1, "jx": 0, "url": detail_url, "header": self.headers}

    def _play_result(self, url):
        result = {"parse": 0, "jx": 0, "url": url, "header": self.headers}
        path = urlsplit(url).path.lower()
        if path.endswith(".m3u8"):
            result["format"] = "application/x-mpegURL"
        elif path.endswith(".mp4"):
            result["format"] = "video/mp4"
        return result

    def manualVideoCheck(self):
        return True

    def isVideoFormat(self, url):
        try:
            parsed = urlsplit(str(url or ""))
            return (
                parsed.scheme in ("http", "https")
                and bool(parsed.netloc)
                and parsed.path.lower().endswith((".m3u8", ".mp4"))
            )
        except ValueError:
            return False

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "", {}]
