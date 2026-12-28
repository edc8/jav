# -*- coding: utf-8 -*-
"""BoutiqueFire CatVodSpider — evidence-only for https://boutiquefire.xyz"""

import json
import re
from urllib.parse import unquote, urljoin, quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    def getDependence(self): return []
    def homeVideoContent(self): return {'list': []}
    def init(self, extend=""):
        options = {}
        if extend:
            try:
                options = json.loads(extend) if isinstance(extend, str) else dict(extend)
            except Exception:
                options = {}
        self.options = options if isinstance(options, dict) else {}
        self.base = str(self.options.get("base_url") or "https://boutiquefire.xyz").rstrip("/")
        self.headers = {
            "User-Agent": self.net.getUserAgent() if getattr(self, "net", None) else "Mozilla/5.0",
            "Referer": self.base + "/",
            "Accept": "application/json, text/html, */*;q=0.8",
            "X-Requested-With": "XMLHttpRequest",
        }

    def homeContent(self, filter):
        # Observed nav type ids 20 / 21; type_id 0 = ajax full list
        return {
            "class": [
                {"type_id": "0", "type_name": "最新"},
                {"type_id": "20", "type_name": "国产视频"},
                {"type_id": "21", "type_name": "中文字幕"},
            ],
            "filters": {},
        }

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "0")
        pg = str(pg or "1")
        if tid in ("0", "all", ""):
            items, total, limit = self._list_ajax(pg)
        else:
            items, total, limit = self._list_type_html(tid, pg)
        page = int(pg)
        if total and limit:
            pagecount = (total + limit - 1) // limit
        else:
            pagecount = page + 1 if items else page
        return {"list": items, "page": page, "pagecount": max(pagecount, page),
                "limit": limit, "total": total}

    def searchContent(self, key, quick, pg="1"):
        pg = str(pg or "1")
        wd = quote(str(key or "").strip())
        if pg == "1":
            path = "/index.php/vod/search/wd/%s.html" % wd
        else:
            path = "/index.php/vod/search/wd/%s/page/%s.html" % (wd, pg)
        html = self._text(self.base + path)
        items = self._parse_cards(html) if html else []
        page = int(pg)
        return {"list": items, "page": page,
                "pagecount": page + 1 if items else page,
                "limit": len(items) or 48, "total": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        out = []
        for raw in ids:
            vid = str(raw).strip()
            html = self._text(
                self.base + "/index.php/vod/play/id/%s/sid/1/nid/1.html" % vid
            )
            name = vid
            pic = ""
            if html:
                name = self._title(html, vid)
                pics = re.findall(
                    r"/upload/vod/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)", html
                )
                if pics:
                    pic = self._abs(pics[0])
            # stable play value: vod_id|sid|nid
            out.append(
                {
                    "vod_id": vid,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_play_from": "默认",
                    "vod_play_url": "正片$%s|1|1" % vid,
                }
            )
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id or "").split("|")
        if len(parts) == 3:
            vid, sid, nid = parts
        else:
            vid, sid, nid = str(id or ""), "1", "1"
        html = self._text(
            self.base
            + "/index.php/vod/play/id/%s/sid/%s/nid/%s.html" % (vid, sid, nid)
        )
        url = self._player_url(html)
        if not url:
            # 直链提取不到交播放页嗅探兜底, 不返回空地址
            play_page = self.base + "/index.php/vod/play/id/%s/sid/%s/nid/%s.html" % (vid, sid, nid)
            return {"parse": 1, "url": play_page,
                    "header": {"User-Agent": self.headers["User-Agent"], "Referer": self.base + "/"}}
        return {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": self.headers["User-Agent"],
                "Referer": self.base + "/",
            },
        }

    # --- evidence-backed helpers ---

    def _list_ajax(self, pg):
        url = self.base + "/index.php/ajax/data"
        data = None
        try:
            data = self.net.json(
                url,
                {
                    "headers": self.headers,
                    "params": {"mid": "1", "page": str(pg)},
                    "timeout": 8000,
                    "callTimeout": 8000,
                },
            )
        except Exception:
            data = None
        try:
            code = int(data.get("code") or 0) if isinstance(data, dict) else 0
        except Exception:
            code = 0
        if not isinstance(data, dict) or code != 1:
            return [], 0, 10
        rows = data.get("list") or []
        items = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            vid = str(row.get("vod_id") or "").strip()
            if not vid:
                continue
            items.append(
                {
                    "vod_id": vid,
                    "vod_name": str(row.get("vod_name") or vid),
                    "vod_pic": self._abs(str(row.get("vod_pic") or "")),
                    "vod_remarks": str(row.get("vod_remarks") or ""),
                }
            )
        try:
            total = int(data.get("total") or len(items))
        except Exception:
            total = len(items)
        return items, total, 10

    def _list_type_html(self, tid, pg):
        if str(pg) == "1":
            path = "/index.php/vod/type/id/%s.html" % tid
        else:
            path = "/index.php/vod/type/id/%s/page/%s.html" % (tid, pg)
        html = self._text(self.base + path)
        if not html:
            return [], 0, 48
        items = self._parse_cards(html)
        total = 0
        m = re.search(r"共计\s*(\d+)\s*个视频", html)
        if m:
            total = int(m.group(1))
        return items, total, 48

    def _parse_cards(self, html):
        items = []
        seen = set()
        for block in re.split(r'class="[^"]*video[^"]*"', html)[1:]:
            ids = re.findall(r"/index\.php/vod/play/id/(\d+)/", block)
            if not ids:
                continue
            vid = ids[0]
            if vid in seen:
                continue
            name = ""
            m = re.search(r'class="title[^"]*"[^>]*>([^<]+)<', block)
            if m:
                name = m.group(1).strip()
            if not name:
                continue
            pic = ""
            m = re.search(r"background-image:\s*url\(['\"]?([^'\"]+)['\"]?\)", block)
            if m:
                pic = self._abs(m.group(1))
            seen.add(vid)
            items.append({"vod_id": vid, "vod_name": name, "vod_pic": pic})
        return items

    def _player_url(self, html):
        if not html:
            return ""
        start = html.find("player_aaaa")
        if start < 0:
            m = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html.replace("\\/", "/"))
            return m.group(1) if m else ""
        brace = html.find("{", start)
        if brace < 0:
            return ""
        depth = 0
        end = -1
        for i, ch in enumerate(html[brace:], brace):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end < 0:
            return ""
        try:
            data = json.loads(html[brace : end + 1])
        except Exception:
            return ""
        url = str(data.get("url") or "").strip()
        try:
            enc = int(data.get("encrypt") or 0)
        except Exception:
            enc = 0
        if enc == 1:
            url = unquote(url)
        elif enc == 2:
            try:
                import base64

                url = unquote(base64.b64decode(url).decode("utf-8", "ignore"))
            except Exception:
                return ""
        return url

    def _text(self, url):
        try:
            resp = self.net.req(
                url,
                {
                    "headers": {
                        "User-Agent": self.headers["User-Agent"],
                        "Referer": self.base + "/",
                        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                    },
                    "timeout": 8000,
                    "callTimeout": 8000,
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

    def _title(self, html, fallback):
        m = re.search(r"<title>([^<]+)</title>", html)
        if not m:
            return fallback
        name = m.group(1)
        name = re.split(r"在线播放|详情|第\d+集|\s*-\s*", name)[0].strip()
        return name or fallback

    def _abs(self, path):
        if not path:
            return ""
        path = str(path).strip().strip("'\"")
        if path.startswith("//"):
            return "https:" + path
        if path.startswith("http"):
            return path
        return urljoin(self.base + "/", path)
