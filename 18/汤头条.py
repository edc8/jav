# -*- coding: utf-8 -*-
# 汤头条 蜂蜜TVBox点播源
# 新域名(发布页 dlk.abc90.com/ttt/ 2026-12-28): https://cut.ttt5.fit/ttt/
# 结构: 分类 /vodtype/{tid}.html 分页 /vodtype/{tid}-{pg}.html
#       详情 /{id}.html (m3u8在 textarea#__v3_u) 搜索 /s/{wd}.html
import re
from urllib.parse import quote

import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        pass

HOST = "https://cut.ttt5.fit"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASSES = [
    ("20", "国产精品"), ("21", "麻豆原创"), ("22", "网红泄密"),
    ("23", "狼友探花"), ("24", "福利主播"), ("25", "中文剧情"),
    ("26", "日韩无码"), ("27", "高清有码"), ("28", "制服诱惑"),
    ("29", "人妻熟女"), ("30", "童颜巨乳"), ("31", "禁忌乱伦"),
    ("32", "口交潮吹"), ("33", "重口调教"), ("34", "欧美性爱"),
    ("35", "里番动漫"), ("36", "港台三级"), ("37", "热门AI短剧"),
]


class Spider(BaseSpider):
    def getName(self):
        return "汤头条"

    def getDependence(self):
        return []

    def init(self, extend=""):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA, "Referer": HOST + "/ttt/"})
        return {}

    def isVideoFormat(self, url):
        return bool(url) and (".m3u8" in url or ".mp4" in url)

    def manualVideoCheck(self):
        return False

    def _get(self, path):
        try:
            r = self.session.get(HOST + path, timeout=8)
            if r.status_code == 200:
                return r.text
        except Exception:
            pass
        return ""

    def _parse_list(self, html):
        items = []
        seen = set()
        for m in re.finditer(
                r'<a class="video-pic[^"]*" data-original="([^"]*)" href="/(\d+)\.html" title="([^"]*)"',
                html or ""):
            pic, vid, title = m.groups()
            if vid in seen or not title.strip():
                continue
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": "",
            })
        return items

    def homeContent(self, filter=False):
        return {"class": [{"type_id": tid, "type_name": name} for tid, name in CLASSES]}

    def homeVideoContent(self):
        return {"list": self._parse_list(self._get("/ttt/"))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = max(1, int(str(pg).strip() or 1))
        except Exception:
            page = 1
        path = "/vodtype/%s.html" % tid if page == 1 else "/vodtype/%s-%d.html" % (tid, page)
        vods = self._parse_list(self._get(path))
        return {"page": page, "pagecount": 999, "limit": len(vods) or 20,
                "total": 999 * 20, "list": vods}

    def detailContent(self, ids):
        vid = str(ids[0]).strip() if ids else ""
        if not vid:
            return {"list": []}
        html = self._get("/%s.html" % vid)
        title = ""
        m = re.search(r"<h1[^>]*>([^<]+)</h1>", html)
        if m:
            title = m.group(1).replace("在线播放", "").strip()
        pic = ""
        pm = re.search(r'id="__v3_p"[^>]*>([^<]+)</textarea>', html)
        if pm:
            pic = pm.group(1).strip()
        play = ""
        um = re.search(r'id="__v3_u"[^>]*>([^<]+)</textarea>', html)
        if um:
            play = um.group(1).strip()
        return {"list": [{
            "vod_id": vid,
            "vod_name": title or "汤头条",
            "vod_pic": pic,
            "vod_play_from": "汤头条",
            "vod_play_url": "正片$%s" % (play or vid),
        }]}

    def searchContent(self, key, quick, pg="1"):
        try:
            page = max(1, int(str(pg).strip() or 1))
        except Exception:
            page = 1
        path = "/s/%s.html" % quote(str(key)) if page == 1 else "/s/%s-%d.html" % (quote(str(key)), page)
        vods = self._parse_list(self._get(path))
        return {"page": page, "pagecount": 999, "limit": len(vods) or 20,
                "total": 999 * 20, "list": vods}

    def playerContent(self, flag, id, vipFlags):
        url = str(id).strip()
        if not self.isVideoFormat(url):
            html = self._get("/%s.html" % url)
            um = re.search(r'id="__v3_u"[^>]*>([^<]+)</textarea>', html)
            if um:
                url = um.group(1).strip()
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": UA, "Referer": HOST + "/"}}

    def liveContent(self, url):
        return ""

    def localProxy(self, param):
        return [404, "text/plain", ""]
