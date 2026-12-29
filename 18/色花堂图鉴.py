# -*- coding: utf-8 -*-
# 色花堂图鉴: 原 dyz.shtsp3.lol 云端 CF 拦死; 2026-12-29 探站改官方永久域名 18sht.com
# 分类 /video/{slug}/{pg}/ 详情 /video/{id}/ (页内 m3u8 直链) 搜索 /video/search/{wd}/(跳转 tag 页)
import re, html as html_mod
from urllib.parse import quote, urljoin
try:
    import requests
except Exception:
    requests = None
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def init(self, extend=""): pass

class Spider(BaseSpider):
    def __init__(self):
        self.host = "https://18sht.com"
        self.ua = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
        self.cats = [
            ("new-update", "最近更新"), ("now-month-hot", "热门排行榜"),
            ("chiguaheiliaobaoliao", "吃瓜黑料"), ("luanlun", "家庭乱伦"),
            ("ziwei", "自慰潮吹"), ("renqi", "熟女做爱"), ("tanhua", "约炮探花"),
            ("neishe", "内射中出"), ("juru", "童颜巨乳"), ("siwa", "丝袜美腿"),
            ("huanqi", "少妇换妻"), ("dongman", "成人动漫"), ("anmo", "会所按摩"),
            ("diaojiao", "SM调教"),
        ]
    def getDependence(self):
        return []
    def init(self, extend=""):
        pass
    def _fetch(self, url):
        try:
            r = requests.get(url, headers={"User-Agent": self.ua, "Referer": self.host + "/"},
                             timeout=8, verify=False)
            r.encoding = "utf-8"
            return r.text
        except Exception:
            return ""
    def _parse(self, text):
        out, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="(/video/(\d+)/)"[^>]*>(.*?)</a>', text, re.S):
            vid, block = m.group(2), m.group(3)
            if vid in seen:
                continue
            img = re.search(r'data-src="([^"]+)"', block)
            alt = re.search(r'alt="([^"]*)"', block)
            title = html_mod.unescape(alt.group(1)).strip() if alt else ""
            if not title:
                t = re.search(r'line-clamp[^>]*>([^<]+)<', block)
                title = t.group(1).strip() if t else ""
            if not title or title == "同城约爱":
                continue
            seen.add(vid)
            out.append({"vod_id": vid, "vod_name": title,
                        "vod_pic": img.group(1) if img else "", "vod_remarks": ""})
        return out
    def homeContent(self, filter):
        return {"class": [{"type_id": k, "type_name": v} for k, v in self.cats], "list": []}
    def homeVideoContent(self):
        return {"list": self._parse(self._fetch(self.host + "/video/new-update/"))}
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = f"{self.host}/video/{tid}/" + (f"{pg}/" if pg > 1 else "")
        lst = self._parse(self._fetch(url))
        return {"list": lst, "page": pg, "pagecount": pg + 1 if lst else pg,
                "limit": len(lst), "total": 9999}
    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        url = f"{self.host}/video/{vid}/"
        text = self._fetch(url)
        title = ""
        m = re.search(r'<title>([^<]+)</title>', text)
        if m:
            title = html_mod.unescape(m.group(1)).split("-")[0].strip()
        pic = ""
        m = re.search(r'property="og:image"[^>]+content="([^"]+)"', text)
        if m:
            pic = m.group(1)
        play = url
        m = re.search(r'(https?://[^"\'\s]+\.m3u8[^"\'\s]*)', text)
        if m:
            play = html_mod.unescape(m.group(1))
        return {"list": [{"vod_id": vid, "vod_name": title or f"视频{vid}",
                          "vod_pic": pic, "vod_play_from": "色花堂",
                          "vod_play_url": f"正片${play}"}]}
    def playerContent(self, flag, id, vipFlags=None):
        url = str(id)
        if ".m3u8" not in url and ".mp4" not in url:
            text = self._fetch(url if url.startswith("http") else urljoin(self.host, url))
            m = re.search(r'(https?://[^"\'\s]+\.m3u8[^"\'\s]*)', text)
            if m:
                return {"parse": 0, "url": html_mod.unescape(m.group(1)),
                        "header": {"User-Agent": self.ua, "Referer": self.host + "/"}}
            return {"parse": 1, "url": url,
                    "header": {"User-Agent": self.ua, "Referer": self.host + "/"}}
        return {"parse": 0, "url": url,
                "header": {"User-Agent": self.ua, "Referer": self.host + "/"}}
    def searchContent(self, key, quick, pg="1"):
        text = self._fetch(f"{self.host}/video/search/{quote(str(key))}/")
        return {"list": self._parse(text), "page": 1, "pagecount": 1, "limit": 30, "total": 30}
