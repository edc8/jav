# -*- coding: utf-8 -*-
"""XVideos CatVod Python spider (FongMi self.net.req)."""

import json
import re
from urllib.parse import quote

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 20000

# Observed homepage /c/ links (evidence 2026-12-25)
FALLBACK_CLASSES = [
    {"type_id": "home", "type_name": "首页热门"},
    {"type_id": "/c/Amateur-65", "type_name": "Amateur"},
    {"type_id": "/c/Anal-12", "type_name": "Anal"},
    {"type_id": "/c/Asian_Woman-32", "type_name": "Asian"},
    {"type_id": "/c/Ass-14", "type_name": "Ass"},
    {"type_id": "/c/Big_Ass-24", "type_name": "Big Ass"},
    {"type_id": "/c/Big_Tits-23", "type_name": "Big Tits"},
    {"type_id": "/c/Blonde-20", "type_name": "Blonde"},
    {"type_id": "/c/Blowjob-15", "type_name": "Blowjob"},
    {"type_id": "/c/Brunette-25", "type_name": "Brunette"},
    {"type_id": "/c/Creampie-40", "type_name": "Creampie"},
    {"type_id": "/c/Hardcore-21", "type_name": "Hardcore"},
    {"type_id": "/c/Lesbian-26", "type_name": "Lesbian"},
    {"type_id": "/c/MILF-19", "type_name": "MILF"},
    {"type_id": "/c/Teen-13", "type_name": "Teen"},
]


class Spider(BaseSpider):
    def getDependence(self):
        return []
    def init(self, extend=""):
        self.host = "https://www.xvideos.com"
        self.options = {}
        if extend:
            try:
                self.options = json.loads(extend) if isinstance(extend, str) else dict(extend)
            except Exception:
                self.options = {}
        if not isinstance(self.options, dict):
            self.options = {}
        base = str(self.options.get("base_url") or "").rstrip("/")
        if base:
            self.host = base
        self.ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )

    def getName(self):
        return "XVideos"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        # Always return offline categories first so UI is never blank on net fail
        classes = list(FALLBACK_CLASSES)
        try:
            html = self._fetch(self.host + "/")
            if html:
                seen = {c["type_id"] for c in classes}
                extra = [{"type_id": "home", "type_name": "首页热门"}]
                for href, name in re.findall(r'href="(/c/[^"#]+)"[^>]*>([^<]{1,40})', html):
                    name = name.strip()
                    if not name or href in seen:
                        continue
                    seen.add(href)
                    extra.append({"type_id": href, "type_name": name})
                    if len(extra) >= 40:
                        break
                if len(extra) > 1:
                    classes = extra
        except Exception:
            pass
        return {"class": classes}

    def homeVideoContent(self):
        try:
            return self.categoryContent("home", "1", False, {})
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        idx = page - 1
        tid = str(tid or "home").strip()
        if tid in ("home", "/", ""):
            url = self.host + "/" if idx == 0 else self.host + "/?k=&p=%d" % idx
        elif tid.startswith("/c/"):
            url = "%s%s/%d" % (self.host, tid.rstrip("/"), idx)
        elif tid.startswith("http"):
            url = tid if idx == 0 else tid.rstrip("/") + "/%d" % idx
        else:
            url = "%s/c/%s/%d" % (self.host, tid.strip("/"), idx)
        html = self._fetch(url)
        items = self._parse_list(html)
        limit = 27
        pagecount = page + 1 if items else max(page, 1)
        try:
            result = self.page(items, page, limit)
        except Exception:
            result = {
                "list": items,
                "page": page,
                "pagecount": pagecount,
                "limit": limit,
                "total": len(items),
            }
        result["pagecount"] = pagecount
        return result

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        idx = page - 1
        q = quote(str(key or "").strip())
        url = "%s/?k=%s&p=%d" % (self.host, q, idx)
        html = self._fetch(url)
        items = self._parse_list(html)
        limit = 24
        pagecount = page + 1 if items else max(page, 1)
        try:
            result = self.page(items, page, limit)
        except Exception:
            result = {
                "list": items,
                "page": page,
                "pagecount": pagecount,
                "limit": limit,
                "total": len(items),
            }
        result["pagecount"] = pagecount
        return result

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vid = str(ids[0] if isinstance(ids, list) else ids).strip()
        if vid.startswith("http"):
            url = vid
        else:
            path = vid if vid.startswith("/") else "/" + vid
            url = self.host + path
        html = self._fetch(url)
        title = self._meta_title(html) or vid
        pic = self._meta_thumb(html)
        m3u8 = self._re(r"html5player\.setVideoHLS\('([^']+)'\)", html)
        high = self._re(r"html5player\.setVideoUrlHigh\('([^']+)'\)", html)
        low = self._re(r"html5player\.setVideoUrlLow\('([^']+)'\)", html)
        play_from = []
        play_url = []
        if m3u8:
            play_from.append("HLS")
            play_url.append("正片$%s" % m3u8)
        mp4_lines = []
        if high:
            mp4_lines.append("高清$%s" % high)
        if low:
            mp4_lines.append("标清$%s" % low)
        if mp4_lines:
            play_from.append("MP4")
            play_url.append("#".join(mp4_lines))
        if not play_from:
            cu = self._ld_content_url(html)
            if cu:
                play_from.append("MP4")
                play_url.append("正片$%s" % cu)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic or "",
            "vod_content": title,
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        play = str(id or "").strip()
        header = {
            "User-Agent": self.ua,
            "Referer": self.host + "/",
            "Origin": self.host,
        }
        if play.startswith("http"):
            return {"parse": 0, "url": play, "header": header}
        if play.startswith("video.") or play.startswith("/video."):
            detail = self.detailContent([play])
            lst = detail.get("list") or []
            if lst:
                purl = (lst[0].get("vod_play_url") or "").split("$$$")[0]
                if "$" in purl:
                    play = purl.split("$", 1)[1].split("#")[0]
        return {"parse": 0, "url": play, "header": header}

    def _headers(self):
        return {
            "User-Agent": self.ua,
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    def _fetch(self, url):
        """Use self.net.req per FongMi docs; tolerate older net.get if present."""
        opts = {
            "headers": self._headers(),
            "timeout": TIMEOUT_MS,
            "callTimeout": TIMEOUT_MS,
        }
        net = getattr(self, "net", None)
        if net is None:
            return ""
        if hasattr(net, "req"):
            try:
                resp = net.req(url, opts)
            except Exception:
                return ""
            if not isinstance(resp, dict):
                return str(resp or "")
            if resp.get("error"):
                return ""
            code = resp.get("code")
            if code is not None:
                try:
                    if not (200 <= int(code) < 300):
                        return ""
                except Exception:
                    pass
            content = resp.get("content")
            if isinstance(content, bytes):
                return content.decode("utf-8", "ignore")
            return str(content or "")
        if hasattr(net, "get"):
            try:
                r = net.get(url, opts)
            except TypeError:
                try:
                    r = net.get(url)
                except Exception:
                    return ""
            except Exception:
                return ""
            if isinstance(r, bytes):
                return r.decode("utf-8", "ignore")
            if isinstance(r, dict):
                body = r.get("content") or r.get("body") or r.get("text") or ""
                if isinstance(body, bytes):
                    return body.decode("utf-8", "ignore")
                return str(body)
            return str(r or "")
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        blocks = re.split(r'(?=<div[^>]+id="video_[a-zA-Z0-9]+")', html)
        seen = set()
        for block in blocks:
            m_id = re.search(r'id="video_([a-zA-Z0-9]+)"', block)
            if not m_id:
                continue
            key = m_id.group(1)
            if key in seen:
                continue
            href_m = re.search(r'href="(/video\.[^"]+)"', block)
            if not href_m:
                continue
            href = href_m.group(1)
            title = ""
            tm = re.search(r'title="([^"]+)"', block)
            if tm:
                title = self._unescape(tm.group(1)).strip()
            if not title:
                title = key
            pic = ""
            im = re.search(r'data-src="(https://[^"]+)"', block)
            if not im:
                im = re.search(r'src="(https://[^"]*thumb[^"]*)"', block)
            if im:
                pic = im.group(1)
                if "lightbox-blank" in pic:
                    pic = ""
            remarks = ""
            dm = re.search(r'class="duration"[^>]*>([^<]+)', block)
            if dm:
                remarks = dm.group(1).strip()
            seen.add(key)
            items.append(
                {
                    "vod_id": href.lstrip("/"),
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": remarks,
                }
            )
        if items:
            return items
        for href, title in re.findall(
            r'href="(/video\.[^"]+)"[^>]*title="([^"]+)"', html or ""
        ):
            vod_id = href.lstrip("/")
            if vod_id in seen:
                continue
            seen.add(vod_id)
            items.append(
                {
                    "vod_id": vod_id,
                    "vod_name": self._unescape(title),
                    "vod_pic": "",
                    "vod_remarks": "",
                }
            )
        return items

    def _meta_title(self, html):
        t = self._re(r"html5player\.setVideoTitle\('([^']+)'\)", html)
        if t:
            return self._unescape(t)
        for s in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', html or "", re.S
        ):
            try:
                data = json.loads(s)
                if data.get("name"):
                    return self._unescape(str(data["name"]))
            except Exception:
                pass
        og = self._re(r'<meta property="og:title" content="([^"]+)"', html)
        return self._unescape(og) if og else ""

    def _meta_thumb(self, html):
        t = self._re(r"html5player\.setThumbUrl169\('([^']+)'\)", html)
        if not t:
            t = self._re(r"html5player\.setThumbUrl\('([^']+)'\)", html)
        if t:
            return t
        return self._re(r'<meta property="og:image" content="([^"]+)"', html) or ""

    def _ld_content_url(self, html):
        for s in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', html or "", re.S
        ):
            try:
                data = json.loads(s)
                if data.get("contentUrl"):
                    return str(data["contentUrl"])
            except Exception:
                pass
        return ""

    @staticmethod
    def _page_num(pg):
        try:
            return max(int(str(pg or "1")), 1)
        except Exception:
            return 1

    @staticmethod
    def _re(pattern, text):
        m = re.search(pattern, text or "")
        return m.group(1) if m else None

    @staticmethod
    def _unescape(s):
        if not s:
            return ""
        return (
            s.replace("&#039;", "'")
            .replace("&quot;", '"')
            .replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
        )
