# -*- coding: utf-8 -*-
# 夜夜春梦 - 探站 2026-12-29: www.yycm6.wiki 跳转 qzkr.yycm8.homes
# 分类 /cn/home/web/index.php/vod/type/id/{tid}.html 分页 .../page/{pg}.html
# 列表 a.video-link -> /vod/play/id/{id}/sid/1/nid/1.html, 封面 data-background
# 播放页 var player_data={...,"url":"...m3u8"} 搜索 /vod/search.html?wd=
import re, json
from html import unescape
from urllib.parse import quote, urljoin
import requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"
HOST = "https://qzkr.yycm8.homes"
PREFIX = "/cn/home/web/index.php"
CATS = [("20","华语自拍"),("25","精选字幕"),("21","精品传媒"),("27","骑兵有码"),
("33","另类重口"),("35","二次元动漫"),("23","探花约炮"),("37","成人AI短剧"),
("26","亚洲无码"),("22","黑料吃瓜"),("34","欧美无码"),("32","多人淫乱"),
("24","直播大秀"),("28","丝袜诱惑"),("36","三级电影"),("30","美乳巨乳"),
("31","乱伦专区"),("29","邻家人妻")]

class Spider(BaseSpider):
    def getDependence(self): return []
    def init(self, extend=""): pass
    def getName(self): return "夜夜春梦"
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
        for m in re.finditer(r'<a[^>]+class="video-link"[^>]+href="[^"]*/vod/play/id/(\d+)/[^"]*"[^>]*title="([^"]*)"[^>]*>(.*?)</a>', html, re.S):
            vid, title, block = m.group(1), unescape(m.group(2)).strip(), m.group(3)
            if vid in seen or not title: continue
            seen.add(vid)
            pic = re.search(r'data-background="([^"]+)"', block)
            items.append({"vod_id": vid, "vod_name": title,
                          "vod_pic": pic.group(1) if pic else "", "vod_remarks": ""})
        if not items:  # 兜底: 任意 play 链接 + title
            for m in re.finditer(r'href="[^"]*/vod/play/id/(\d+)/[^"]*"[^>]*title="([^"]+)"', html):
                if m.group(1) in seen: continue
                seen.add(m.group(1))
                items.append({"vod_id": m.group(1), "vod_name": unescape(m.group(2)).strip(), "vod_pic": "", "vod_remarks": ""})
        return items
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        path = f"{PREFIX}/vod/type/id/{tid}.html" if pg <= 1 else f"{PREFIX}/vod/type/id/{tid}/page/{pg}.html"
        items = self._parse(self._get(path))
        return {"list": items, "page": pg, "pagecount": pg + 1 if items else pg, "limit": len(items), "total": 0}
    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        html = self._get(f"{PREFIX}/vod/play/id/{vid}/sid/1/nid/1.html")
        name = ""
        m = re.search(r'property="og:title" content="([^"]+)"', html)
        if m: name = unescape(m.group(1)).split(" 正片")[0].strip()
        pic = re.search(r'property="og:image" content="([^"]+)"', html)
        return {"list": [{"vod_id": vid, "vod_name": name or "夜夜春梦",
                "vod_pic": pic.group(1) if pic else "",
                "vod_play_from": "在线播放", "vod_play_url": f"播放${vid}"}]}
    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        path = f"{PREFIX}/vod/search.html?wd={quote(str(key))}"
        if pg > 1: path = f"{PREFIX}/vod/search/page/{pg}.html?wd={quote(str(key))}"
        items = self._parse(self._get(path))
        return {"list": items, "page": pg, "pagecount": pg + 1 if items else pg, "limit": len(items), "total": 0}
    def playerContent(self, flag, id, vipFlags):
        play = f"{HOST}{PREFIX}/vod/play/id/{id}/sid/1/nid/1.html"
        html = self._get(f"{PREFIX}/vod/play/id/{id}/sid/1/nid/1.html")
        url = ""
        m = re.search(r'player_(?:data|aaaa)\s*=\s*\{.*?"url"\s*:\s*"([^"]+)"', html, re.S)
        if m: url = m.group(1).replace("\\/", "/")
        if not url:
            m = re.search(r'https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*', html)
            if m: url = m.group(0)
        hdr = {"User-Agent": UA, "Referer": play}
        if url and (".m3u8" in url or ".mp4" in url):
            return {"parse": 0, "url": urljoin(HOST, url), "header": hdr}
        return {"parse": 1, "url": play, "header": hdr}
