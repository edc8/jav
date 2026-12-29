# -*- coding: utf-8 -*-
import re
import urllib.parse

import requests
from base.spider import Spider


class Spider(Spider):
    def getDependence(self):
        return []

    def getName(self):
        return "一个区"

    def init(self, extend=""):
        self.host = "https://618242.xyz"
        self.ua = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
        self.headers = {"User-Agent": self.ua, "Referer": self.host + "/"}
        # 2026-12-29 探站: 分类 id 已换新, 名称为 xor128 混淆文本解出
        self.classes = [
            {"type_id": "1", "type_name": "全部"},
            {"type_id": "5", "type_name": "热门"},
            {"type_id": "6", "type_name": "推荐"},
            {"type_id": "54", "type_name": "国产"},
            {"type_id": "10", "type_name": "传媒"},
            {"type_id": "31", "type_name": "黑料"},
            {"type_id": "55", "type_name": "网黄"},
            {"type_id": "56", "type_name": "无码"},
            {"type_id": "7", "type_name": "字幕"},
            {"type_id": "57", "type_name": "JK"},
            {"type_id": "8", "type_name": "欧美"},
            {"type_id": "9", "type_name": "动漫"},
        ]

    def _get(self, url):
        try:
            r = requests.get(url, headers=self.headers, timeout=8, verify=False)
            r.encoding = "utf-8"
            return r.text
        except Exception:
            return ""

    @staticmethod
    def _decrypt(text):
        return "".join(chr(ord(c) ^ 128) for c in (text or ""))

    def _parse_list(self, html):
        # 条目: <a class="vodbox" href="/html/scsc/<混淆标题>.html?kd=<m3u8直链>">
        videos, seen = [], set()
        for m in re.finditer(r'<a[^>]+class="vodbox"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
            href, block = m.group(1), m.group(2)
            kd = re.search(r"[?&]kd=(https?://[^&\"']+\.m3u8[^&\"']*)", href)
            if not kd or kd.group(1) in seen:
                continue
            seen.add(kd.group(1))
            title = ""
            tm = re.search(r'class="km-script"[^>]*>([^<]+)<', block)
            if tm:
                title = self._decrypt(tm.group(1).strip())
            if not title:
                tm = re.search(r"<p[^>]*>([^<]+)<", block)
                title = self._decrypt(tm.group(1).strip()) if tm else "视频"
            pic = ""
            pm = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', block)
            if pm:
                pic = pm.group(1)
                if pic.startswith("//"):
                    pic = "https:" + pic
                elif pic.startswith("/"):
                    pic = self.host + pic
            videos.append({
                "vod_id": urllib.parse.quote(kd.group(1), safe=""),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": "",
            })
        return videos

    def homeContent(self, filter):
        return {"class": self.classes, "list": []}

    def homeVideoContent(self):
        return self.categoryContent("1", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        url = f"{self.host}/index.php/vod/type/id/{tid}.html"
        if page > 1:
            url = f"{self.host}/index.php/vod/type/id/{tid}/page/{page}.html"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page,
                "limit": len(videos), "total": 9999 if videos else 0}

    def detailContent(self, ids):
        vid = str(ids[0] if isinstance(ids, list) and ids else ids)
        return {"list": [{
            "vod_id": vid, "vod_name": "视频", "vod_pic": "",
            "vod_play_from": "默认线路", "vod_play_url": f"正片${vid}",
        }]}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        url = f"{self.host}/index.php/vod/type/id/1/wd/{urllib.parse.quote(key)}/page/{page}.html"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page}

    def playerContent(self, flag, id, vipFlags):
        url = urllib.parse.unquote(str(id))
        hdr = {"User-Agent": self.ua, "Referer": self.host + "/"}
        if url.startswith("http") and (".m3u8" in url or ".mp4" in url):
            return {"parse": 0, "url": url, "header": hdr}
        return {"parse": 1, "url": self.host + "/", "header": hdr}
