# -*- coding: utf-8 -*-
# 有声骚麦: 2026-12-29 探站, 站已换结构 (旧 cate_detail/toplist/play.php 失效)
# 分类 /category.php?slug=c1796985329&page=N, 条目 /read/{id}.html
# 详情页选集 /read/{book}-{ep}.html, 音频 <audio src="/uploads/audio/{book}/{ep}.mp3">
# 搜索 /search.php?q={wd}, 热榜 /rank.php, 全部 /novels.php
import html as html_lib
import re
import urllib.parse

import requests
from base.spider import Spider


class Spider(Spider):
    def getDependence(self):
        return []

    def getName(self):
        return "有声骚麦"

    def init(self, extend=""):
        self.host = "https://www.yssm5.xyz"
        self.ua = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
        self.headers = {"User-Agent": self.ua, "Referer": self.host + "/"}
        self.classes = [
            {"type_id": "c1796985329", "type_name": "有声连载"},
            {"type_id": "c1796985340", "type_name": "单章小说"},
            {"type_id": "c1796985367", "type_name": "淫词艳曲"},
            {"type_id": "rank", "type_name": "热榜"},
            {"type_id": "novels", "type_name": "全部小说"},
        ]

    def _get(self, url):
        try:
            r = requests.get(url, headers=self.headers, timeout=8, verify=False)
            r.encoding = "utf-8"
            return r.text
        except Exception:
            return ""

    def _parse_list(self, html):
        videos, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="/read/(\d+)\.html"[^>]*title="([^"]*)"', html):
            vid, name = m.group(1), html_lib.unescape(m.group(2)).strip()
            if vid in seen:
                continue
            seen.add(vid)
            videos.append({"vod_id": vid, "vod_name": name or vid,
                           "vod_pic": "", "vod_remarks": ""})
        return videos

    def homeContent(self, filter):
        return {"class": self.classes, "list": []}

    def homeVideoContent(self):
        return self.categoryContent("c1796985329", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        if tid == "rank":
            url = f"{self.host}/rank.php" + (f"?page={page}" if page > 1 else "")
        elif tid == "novels":
            url = f"{self.host}/novels.php" + (f"?page={page}" if page > 1 else "")
        else:
            url = f"{self.host}/category.php?slug={tid}&page={page}"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page,
                "limit": len(videos), "total": 9999 if videos else 0}

    def detailContent(self, ids):
        vid = re.sub(r"\D", "", str(ids[0] if isinstance(ids, list) and ids else ids))
        html = self._get(f"{self.host}/read/{vid}.html")
        name = "有声小说"
        tm = re.search(r"<title>([^<]+)</title>", html)
        if tm:
            name = html_lib.unescape(tm.group(1)).split(" - ")[0].strip() or name
        eps, seen = [], set()
        for m in re.finditer(r'href="/read/%s-(\d+)\.html"[^>]*>\s*<span class="au-ep-no">([^<]+)<' % vid, html):
            ep, label = m.group(1), m.group(2).strip()
            if ep in seen:
                continue
            seen.add(ep)
            eps.append(f"{label}${vid}-{ep}")
        if not eps:
            am = re.search(r'/uploads/audio/%s/(\d+)\.mp3' % vid, html)
            eps = [f"第1集${vid}-{am.group(1)}"] if am else [f"第1集${vid}"]
        return {"list": [{"vod_id": vid, "vod_name": name, "vod_pic": "",
                          "vod_play_from": "有声骚麦",
                          "vod_play_url": "#".join(eps)}]}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        url = f"{self.host}/search.php?q={urllib.parse.quote(key)}"
        if page > 1:
            url += f"&page={page}"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page}

    def playerContent(self, flag, id, vipFlags):
        m = re.match(r"(\d+)-(\d+)$", str(id).strip())
        hdr = {"User-Agent": self.ua, "Referer": self.host + "/"}
        if m:
            book, ep = m.group(1), m.group(2)
            hdr["Referer"] = f"{self.host}/read/{book}-{ep}.html"
            return {"parse": 0, "url": f"{self.host}/uploads/audio/{book}/{ep}.mp3",
                    "header": hdr}
        vid = re.sub(r"\D", "", str(id))
        html = self._get(f"{self.host}/read/{vid}.html")
        am = re.search(r'(/uploads/audio/[^"\']+\.mp3)', html)
        if am:
            return {"parse": 0, "url": self.host + am.group(1), "header": hdr}
        return {"parse": 1, "url": f"{self.host}/read/{vid}.html", "header": hdr}
