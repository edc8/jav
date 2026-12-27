# -*- coding: utf-8 -*-
# 风月阁 - 蜂蜜(FongMi)/TVBox Python 点播源
# 站点: https://qjnl.ydg3.beauty （原 cedgwc.ydg9.skin 跳转至此，2026-12-28 真实IP核对）
import re
import json
import gzip
import base64
import html as html_lib
import urllib.parse
import urllib.request

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.host = "https://qjnl.ydg3.beauty"
        self.ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
        self.classes = [
            {"type_id": "20", "type_name": "国产视频"},
            {"type_id": "21", "type_name": "日韩有码"},
            {"type_id": "22", "type_name": "日韩无码"},
            {"type_id": "23", "type_name": "制服学生"},
            {"type_id": "24", "type_name": "动漫卡通"},
            {"type_id": "25", "type_name": "欧美变态"},
            {"type_id": "26", "type_name": "三级伦理"},
        ]

    def getName(self):
        return "风月阁"

    def init(self, extend=""):
        try:
            ext = json.loads(extend) if isinstance(extend, str) and extend else extend
            if isinstance(ext, dict) and ext.get("host"):
                self.host = str(ext["host"]).rstrip("/")
        except Exception:
            pass

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        return False

    # ---------- 工具 ----------
    def _fetch(self, url, referer=None):
        try:
            headers = {
                "User-Agent": self.ua,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": referer or (self.host + "/"),
            }
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data.decode("utf-8", errors="ignore")
        except Exception:
            return ""

    def _abs(self, url, base=None):
        url = (url or "").strip().replace("\\/", "/")
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("http"):
            return url
        return urllib.parse.urljoin(base or (self.host + "/"), url)

    @staticmethod
    def _text(s):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _parse_list(self, page):
        """列表页: <a href="/{id}.html" style="background-image:url(封面)"> + 标题链接"""
        if not page:
            return []
        titles = {}
        for m in re.finditer(r'<a\s+[^>]*href="/(\d+)\.html"[^>]*>([^<]+)</a>', page):
            titles.setdefault(m.group(1), m.group(2).strip())
        result, seen = [], set()
        for m in re.finditer(r'<a\s+[^>]*href="/(\d+)\.html"[^>]*>', page):
            vid = m.group(1)
            if vid in seen:
                continue
            cover = re.search(r"background-image:\s*url\(['\"]?([^'\")]+)", m.group(0))
            if not cover:
                continue
            seen.add(vid)
            result.append({
                "vod_id": vid,
                "vod_name": self._text(titles.get(vid, "")),
                "vod_pic": self._abs(cover.group(1)),
                "vod_remarks": "高清",
            })
        return result

    @staticmethod
    def _pagecount(page, prefix):
        if not page:
            return 1
        m = re.search(r'href="(' + re.escape(prefix) + r'[^"]*)"[^>]*>\s*尾页', page)
        if m:
            n = re.search(r"[/-](\d+)\.html", m.group(1))
            if n:
                return int(n.group(1))
        nums = re.findall(r'href="' + re.escape(prefix) + r'[^\"]*[/-](\d+)\.html"', page)
        return max((int(x) for x in nums), default=1)

    def _extract_media(self, page):
        """从页面提取直链: player_aaaa / rawUrl / 裸 m3u8|mp4"""
        if not page:
            return ""
        page = page.replace("\\/", "/")
        pm = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*(?:;|</script>)", page, re.S)
        if pm:
            try:
                data = json.loads(pm.group(1))
                url = str(data.get("url") or "")
                enc = str(data.get("encrypt") or "0")
                if enc == "2" and url:
                    url = base64.b64decode(url).decode("utf-8", "ignore")
                if enc in ("1", "2") and url:
                    url = urllib.parse.unquote(url)
                if ".m3u8" in url or ".mp4" in url:
                    return self._abs(url)
            except Exception:
                pass
        for pat in (
            r"""rawUrl\s*=\s*['"]([^'"]+\.m3u8[^'"]*)['"]""",
            r"""["'](https?://[^"']+\.m3u8[^"']*)["']""",
            r"""["'](//[^"']+\.m3u8[^"']*)["']""",
            r"""["'](https?://[^"']+\.mp4[^"']*)["']""",
        ):
            m = re.search(pat, page, re.I)
            if m:
                return self._abs(html_lib.unescape(m.group(1)))
        return ""

    # ---------- 蜂蜜接口 ----------
    def homeContent(self, filter):
        return {"class": self.classes, "filters": {}}

    def homeVideoContent(self):
        page = self._fetch(self.host + "/vodtype/20.html")
        return {"list": self._parse_list(page)[:24]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = max(1, int(pg)) if str(pg).isdigit() else 1
        path = "/vodtype/%s.html" % tid if pg == 1 else "/vodtype/%s-%d.html" % (tid, pg)
        page = self._fetch(self.host + path)
        lst = self._parse_list(page)
        pc = self._pagecount(page, "/vodtype/%s" % tid)
        return {"list": lst, "page": pg, "pagecount": pc, "limit": 72, "total": pc * 72}

    def detailContent(self, ids):
        result = []
        for vid in ids:
            vid = str(vid).strip()
            detail_url = "%s/%s.html" % (self.host, vid)
            page = self._fetch(detail_url)
            if not page:
                continue
            tm = re.search(r'<div class="song-info"[^>]*>\s*<h3>(.*?)</h3>', page, re.S)
            if tm:
                name = self._text(tm.group(1))
            else:
                pt = re.search(r"<title>(.*?)</title>", page, re.S)
                name = self._text(pt.group(1)).split("-")[0].strip() if pt else ""
            pm = re.search(r"background-image:\s*url\(['\"]?([^'\")]+)", page)
            pic = self._abs(pm.group(1)) if pm else ""
            cm = re.search(r"简介：(.*?)</p>", page, re.S)
            content = self._text(cm.group(1)) if cm else name
            # 详情只做本地解析: 有直链用直链, 没有给播放页地址, 播放时再提取/嗅探
            play_id = self._extract_media(page) or "%s/vodplay/%s/1/1.html" % (self.host, vid)
            result.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "高清",
                "vod_content": content,
                "vod_play_from": "在线播放",
                "vod_play_url": "第01集$" + play_id,
            })
        return {"list": result}

    def searchContent(self, key, quick, pg="1"):
        pg = max(1, int(pg)) if str(pg).isdigit() else 1
        ew = urllib.parse.quote(str(key))
        path = "/s/index.html?wd=%s" % ew if pg == 1 else "/s/%s/page/%d.html" % (ew, pg)
        page = self._fetch(self.host + path)
        lst = self._parse_list(page)
        pc = self._pagecount(page, "/s/%s/page" % ew)
        return {"list": lst, "page": pg, "pagecount": pc, "limit": 72, "total": pc * 72}

    def playerContent(self, flag, id, vipFlags):
        url = self._abs(str(id).strip())
        if not self.isVideoFormat(url):
            # 播放页: 先提取直链, 提取不到交壳嗅探
            media = self._extract_media(self._fetch(url))
            if media:
                url = media
        return {
            "parse": 0 if self.isVideoFormat(url) else 1,
            "jx": 0,
            "url": url,
            "header": {"User-Agent": self.ua, "Referer": self.host + "/"},
        }

    def localProxy(self, param):
        return [404, "text/plain", ""]

    def destroy(self):
        pass
