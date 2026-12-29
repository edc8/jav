# coding=utf-8
# 善解人衣 - 蜂蜜标准重写 2026-12-29
# 探站: 旧域 bep.sjry7.pics 跳 qnvq.sjry3.lat; 分类 /vodtype/{20-37}.html 分页 /vodtype/{tid}-{pg}.html
# 详情 /{id}.html 播放页 /vodplay/{id}/1/1.html 搜索 POST /s/index.html wd=
import re, json, base64
import requests
from urllib.parse import quote, unquote
from base.spider import Spider as BaseSpider

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
HOST = "https://qnvq.sjry3.lat"
CLASSES = [
    ("20","素人自拍"),("21","传媒剧情"),("22","网曝黑料"),("23","精品探花"),
    ("24","热舞直播"),("25","高清中字"),("26","亚洲无码"),("27","高清有码"),
    ("28","丝袜诱惑"),("29","人妻熟女"),("30","爆乳嫩妹"),("31","禁忌乱伦"),
    ("32","激情口爆"),("33","重口调教"),("34","欧美性爱"),("35","卡通动漫"),
    ("36","三级伦理"),("37","原创AI短剧"),
]

class Spider(BaseSpider):
    def getName(self):
        return "善解人衣"
    def getDependence(self):
        return []
    def init(self, extend=""):
        self.host = HOST
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
    def _fetch(self, url):
        try:
            r = requests.get(url, headers=self.headers, timeout=8)
            return r.text if r.status_code == 200 else ""
        except Exception:
            return ""
    def homeContent(self, filter):
        return {"class": [{"type_id": t, "type_name": n} for t, n in CLASSES], "list": []}
    def homeVideoContent(self):
        return {"list": self._parse(self._fetch(self.host + "/vodtype/20.html"))[:20]}
    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg) if pg else "1"
        url = f"{self.host}/vodtype/{tid}.html" if pg == "1" else f"{self.host}/vodtype/{tid}-{pg}.html"
        items = self._parse(self._fetch(url))
        return {"list": items, "page": int(pg), "pagecount": 99, "limit": 24, "total": 99 * 24}
    def detailContent(self, ids):
        vid = str(ids[0]) if isinstance(ids, list) and ids else str(ids or "0")
        m = re.search(r'(\d+)', vid)
        vid = m.group(1) if m else "0"
        html = self._fetch(f"{self.host}/{vid}.html")
        title = ""
        t = re.search(r'property="og:title"\s+content="([^"]+)"', html) or re.search(r'<h1[^>]*>([^<]+)</h1>', html)
        if t:
            title = re.sub(r'\s*[-|].*$', '', t.group(1)).strip()
        pic = ""
        p = re.search(r'property="og:image"\s+content="([^"]+)"', html)
        if p:
            pic = p.group(1)
        return {"list": [{
            "vod_id": vid, "vod_name": title or ("善解人衣 " + vid), "vod_pic": pic,
            "vod_remarks": "", "vod_actor": "", "vod_director": "", "vod_content": "",
            "vod_play_from": "播放",
            "vod_play_url": f"播放${self.host}/vodplay/{vid}/1/1.html",
        }]}
    def searchContent(self, key, quick, pg="1"):
        pg = str(pg) if pg else "1"
        html = ""
        try:
            r = requests.post(self.host + "/s/index.html", data={"wd": key},
                              headers=self.headers, timeout=8)
            html = r.text if r.status_code == 200 else ""
        except Exception:
            pass
        if not self._parse(html):
            html = self._fetch(self.host + "/s/index.html?wd=" + quote(key))
        return {"list": self._parse(html), "page": int(pg)}
    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": self.host + "/"}
        if id and str(id).startswith("http") and ".m3u8" in str(id):
            return {"parse": 0, "url": str(id).replace("\\/", "/"), "header": hdr}
        play_url = str(id) if str(id).startswith("http") else f"{self.host}/vodplay/{id}/1/1.html"
        url = self._extract(self._fetch(play_url))
        if not url:
            m = re.search(r'/(\d+)\.html', play_url)
            if m:
                url = self._extract(self._fetch(f"{self.host}/{m.group(1)}.html"))
        if url:
            return {"parse": 0, "url": url, "header": hdr}
        return {"parse": 1, "url": play_url, "header": hdr}
    def _parse(self, html):
        items, seen = [], set()
        if not html:
            return items
        for m in re.finditer(r'<a[^>]*href="/(\d+)\.html"[^>]*(?:title="([^"]*)")?[^>]*>(.*?)</a>', html, re.S):
            vid, title, inner = m.group(1), (m.group(2) or "").strip(), m.group(3)
            if vid in seen:
                continue
            if not title:
                alt = re.search(r'<img[^>]*alt="([^"]+)"', inner)
                title = alt.group(1).strip() if alt else ""
            if not title:
                sp = re.search(r'class="[^"]*(?:video-title|name)[^"]*"[^>]*>([^<]+)<', inner)
                title = sp.group(1).strip() if sp else ""
            if not title:
                continue
            seen.add(vid)
            pic = ""
            pm = re.search(r'data-original="([^"]+)"', inner) or re.search(r'<img[^>]*src="(https?://[^"]+)"', inner)
            if pm:
                pic = pm.group(1)
            items.append({"vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_remarks": ""})
        return items
    def _extract(self, html):
        if not html:
            return None
        m = re.search(r'var\s+player_aaaa\s*=\s*(\{.*?\})\s*;?\s*</script>', html, re.S) or \
            re.search(r'player_aaaa\s*=\s*(\{[^\n]+\})', html)
        if m:
            try:
                d = json.loads(m.group(1))
                u = d.get("url", "")
                enc = str(d.get("encrypt", "0"))
                if enc == "1":
                    u = unquote(u)
                elif enc == "2":
                    u = unquote(base64.b64decode(u).decode("utf-8", "ignore"))
                u = u.replace("\\/", "/")
                if u.startswith("http") and (".m3u8" in u or ".mp4" in u):
                    return u
            except Exception:
                pass
        m = re.search(r'rawUrl\s*=\s*[\'"]([^\'"]+\.m3u8[^\'"]*)[\'"]', html)
        if m:
            return m.group(1).replace("\\/", "/")
        cands = re.findall(r'https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*', html.replace("\\/", "/"))
        if cands:
            return cands[0]
        for b in re.findall(r'[A-Za-z0-9+/=]{60,}', html):
            try:
                dec = base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
                mm = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', dec)
                if mm:
                    return mm.group(0)
            except Exception:
                continue
        return None
