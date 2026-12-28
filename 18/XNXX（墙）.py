# -*- coding: utf-8 -*-
"""XNXX CatVodSpider — evidence-only for https://www.xnxx.com"""

import re
from html import unescape
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    def getDependence(self):
        return []
    def homeVideoContent(self):
        return {'list': []}
    def init(self, extend=""):
        self.base = "https://www.xnxx.com"
        self.headers = {
            "User-Agent": self.net.getUserAgent() if getattr(self, "net", None) else "Mozilla/5.0",
            "Referer": self.base + "/",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        # type_id → path template; {pg} replaced for page>1
        self.classes = [
            {"type_id": "hits", "type_name": "Hits"},
            {"type_id": "best", "type_name": "Best"},
            {"type_id": "todays-selection", "type_name": "Today"},
            {"type_id": "search:amateur", "type_name": "Amateur"},
            {"type_id": "search:milf", "type_name": "MILF"},
            {"type_id": "search:teen", "type_name": "Teen"},
            {"type_id": "search:lesbian", "type_name": "Lesbian"},
            {"type_id": "search:asian", "type_name": "Asian"},
        ]

    def homeContent(self, filter):
        return {"class": list(self.classes), "filters": {}}

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or "1")
        tid = str(tid or "hits")
        url = self._list_url(tid, pg)
        html = self._text(url)
        items = self._parse_list(html) if html else []
        # site pages are open-ended; approximate so UI can continue
        limit = 36
        page = int(pg)
        return {"list": items, "page": page,
                "pagecount": page + 1 if len(items) >= limit else page,
                "limit": limit, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        pg = str(pg or "1")
        q = quote(str(key or "").strip().replace(" ", "+"), safe="+")
        if str(pg) == "1":
            url = self.base + "/search/" + q
        else:
            url = self.base + "/search/" + q + "/" + str(pg)
        html = self._text(url)
        items = self._parse_list(html) if html else []
        limit = 36
        page = int(pg)
        return {"list": items, "page": page,
                "pagecount": page + 1 if len(items) >= limit else page,
                "limit": limit, "total": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        out = []
        for raw in ids:
            path = str(raw).strip()
            path = self._norm_path(path)
            html = self._text(self.base + path)
            name = path.rsplit("/", 1)[-1].replace("_", " ")
            pic = ""
            if html:
                tm = re.search(r"<title>([^<]+)</title>", html, re.I)
                if tm:
                    name = re.sub(r"\s*-\s*XNXX\.COM\s*$", "", tm.group(1), flags=re.I).strip()
                pm = re.search(
                    r"html5player\.setThumbUrl[^(]*\(['\"]([^'\"]+)['\"]\)", html
                )
                if pm:
                    pic = pm.group(1)
            out.append(
                {
                    "vod_id": path,
                    "vod_name": unescape(name),
                    "vod_pic": pic,
                    "vod_play_from": "XNXX",
                    "vod_play_url": "正片$%s" % path,
                }
            )
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        path = self._norm_path(str(id or "").strip())
        html = self._text(self.base + path)
        url = self._play_url(html)
        if not url:
            return {"parse": 0, "url": "", "msg": "no player url"}
        return {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": self.headers["User-Agent"],
                "Referer": self.base + "/",
            },
        }

    def _norm_path(self, path):
        if path.startswith("http://") or path.startswith("https://"):
            from urllib.parse import urlparse
            path = urlparse(path).path or "/"
        if not path.startswith("/"):
            path = "/video-" + path
        return path

    # ----- helpers (evidence-backed) -----

    def _list_url(self, tid, pg):
        if tid.startswith("search:"):
            q = quote(tid.split(":", 1)[1].replace(" ", "+"), safe="+")
            if str(pg) == "1":
                return self.base + "/search/" + q
            return self.base + "/search/" + q + "/" + str(pg)
        # hits / best / todays-selection
        path = tid.strip("/")
        if str(pg) == "1":
            return self.base + "/" + path
        return self.base + "/" + path + "/" + str(pg)

    def _parse_list(self, html):
        items = []
        seen = set()
        for href, name in re.findall(
            r'href="(/video-[a-zA-Z0-9]+/[^"]+)"[^>]*>([^<]{2,200})</a>', html
        ):
            if href in seen:
                continue
            seen.add(href)
            items.append(
                {
                    "vod_id": href,
                    "vod_name": unescape(name.strip()),
                    "vod_pic": "",
                }
            )
        pic_map = {}
        for m in re.finditer(
            r'href="(/video-[a-zA-Z0-9]+/[^"]+)"[^>]*>\s*<picture>.*?data-srcset="([^"]+)"',
            html,
            re.S,
        ):
            pic_map[m.group(1)] = m.group(2).split()[0]
        if not pic_map:
            for m in re.finditer(
                r'href="(/video-[a-zA-Z0-9]+/[^"]+)"[^>]*>.*?data-src="([^"]+)"',
                html,
                re.S,
            ):
                pic_map.setdefault(m.group(1), m.group(2))
        for it in items:
            it["vod_pic"] = pic_map.get(it["vod_id"], "")
        return items

    def _play_url(self, html):
        if not html:
            return ""
        # prefer HLS, then high mp4, then low
        for pat in (
            r"html5player\.setVideoHLS\(['\"]([^'\"]+)['\"]\)",
            r"html5player\.setVideoUrlHigh\(['\"]([^'\"]+)['\"]\)",
            r"html5player\.setVideoUrlLow\(['\"]([^'\"]+)['\"]\)",
        ):
            m = re.search(pat, html)
            if m:
                return m.group(1)
        return ""

    def _text(self, url):
        try:
            resp = self.net.req(
                url,
                {
                    "headers": self.headers,
                    "timeout": 20000,
                    "callTimeout": 20000,
                },
            )
        except Exception:
            return ""
        if not isinstance(resp, dict) or resp.get("error"):
            return ""
        try:
            if resp.get("code") is not None and int(resp["code"]) >= 400:
                return ""
        except Exception:
            pass
        content = resp.get("content")
        if content is None:
            return ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content)
