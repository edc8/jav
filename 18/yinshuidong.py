# -*- coding: utf-8 -*-
# yinshuidong/aikankan - 探站 2026-12-29: aikankan.sbs 首页为发布页,
# 真站 /index.php/index/home.html; 分类ID已换新(20起), 列表 article.card
# a.card-picture href=/index.php/vod/detail/id/{id}.html aria-label=标题 img src封面
# 播放页 player_aaaa url m3u8; 搜索 /index.php/vod/search/wd/{wd}.html
import re
from html import unescape
from urllib.parse import quote, urljoin
import requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"
HOST = "https://aikankan.sbs"
CATS = [("20","国产精品"),("21","AI短剧"),("23","传媒影视"),("22","日韩专区"),("24","极品另类"),
("26","国产乱伦"),("27","人妻少妇"),("28","自拍偷拍"),("29","网爆黑料"),("30","探花约炮"),
("31","网红主播"),("32","丝袜诱惑"),("33","明星换脸"),("34","三级伦理"),("56","国产SM"),
("59","淫乱学生"),("42","日本无码"),("43","日本有码"),("45","中文字幕"),("46","熟女人妻"),
("47","强奸乱伦"),("48","欧美专区"),("57","少女萝莉"),("49","AV解说"),("50","SM调教"),
("51","丝袜制服"),("52","女同男同"),("54","TS人妖"),("55","巨乳翘臀"),("58","媚黑母狗"),("25","极品女优")]

class Spider(BaseSpider):
    def getDependence(self): return []
    def init(self, extend=""): pass
    def getName(self): return "yinshuidong"
    def _get(self, path):
        try:
            r = requests.get(HOST + path, headers={"User-Agent": UA, "Referer": HOST + "/"}, timeout=8, verify=False)
            r.encoding = "utf-8"
            return r.text if r.status_code == 200 else ""
        except Exception:
            return ""
    def homeContent(self, filter):
        return {"class": [{"type_id": i, "type_name": n} for i, n in CATS], "filters": {}}
    def homeVideoContent(self): return {"list": []}
    def _parse(self, html):
        items, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="/index\.php/vod/detail/id/(\d+)\.html"[^>]*aria-label="([^"]*)"[^>]*>(.*?)</a>', html, re.S):
            vid, title, block = m.group(1), unescape(m.group(2)).strip(), m.group(3)
            if vid in seen or not title: continue
            seen.add(vid)
            pic = re.search(r'<img[^>]+src="([^"]+)"', block)
            items.append({"vod_id": vid, "vod_name": title,
                          "vod_pic": pic.group(1) if pic else "", "vod_remarks": ""})
        return items
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        path = f"/index.php/vod/type/id/{tid}.html" if pg <= 1 else f"/index.php/vod/type/id/{tid}/page/{pg}.html"
        items = self._parse(self._get(path))
        return {"list": items, "page": pg, "pagecount": pg + 1 if items else pg, "limit": len(items), "total": 0}
    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        html = self._get(f"/index.php/vod/detail/id/{vid}.html")
        name = ""
        m = re.search(r'property="og:title" content="([^"]+)"', html) or re.search(r"<title>([^<]+)</title>", html)
        if m: name = unescape(m.group(1)).split("-")[0].strip()
        pic = re.search(r'property="og:image" content="([^"]+)"', html)
        return {"list": [{"vod_id": vid, "vod_name": name or "视频",
                "vod_pic": pic.group(1) if pic else "",
                "vod_play_from": "在线播放", "vod_play_url": f"播放${vid}"}]}
    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        path = f"/index.php/vod/search/wd/{quote(str(key))}.html" if pg <= 1 else f"/index.php/vod/search/page/{pg}/wd/{quote(str(key))}.html"
        items = self._parse(self._get(path))
        return {"list": items, "page": pg, "pagecount": pg + 1 if items else pg, "limit": len(items), "total": 0}
    def playerContent(self, flag, id, vipFlags):
        play = f"{HOST}/index.php/vod/play/id/{id}/sid/1/nid/1.html"
        html = self._get(f"/index.php/vod/play/id/{id}/sid/1/nid/1.html")
        url = ""
        m = re.search(r'player_(?:aaaa|data)\s*=\s*\{.*?"url"\s*:\s*"([^"]+)"', html, re.S)
        if m: url = m.group(1).replace("\\/", "/")
        hdr = {"User-Agent": UA, "Referer": play}
        if url and (".m3u8" in url or ".mp4" in url):
            return {"parse": 0, "url": urljoin(HOST, url), "header": hdr}
        return {"parse": 1, "url": play, "header": hdr}
