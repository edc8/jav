# -*- coding: utf-8 -*-
# 51短剧: 2026-12-29 探站, 站已换 SEO 结构 (旧 explore-drama/drama-play 路由 404)
# 主站 ceiling.sysrycady.com (发布页 51dj20.com 跳转链), 分类 /ai-duanju/ 分页 /ai-duanju/2/
# 列表卡片 /video/{id}/, 详情 GET /api/videos/{id}, 播放 GET /api/videos/{id}/play?ep=N -> video_url m3u8
# 搜索 /search/video/{wd}/
import html as html_lib
import re
import urllib.parse

import requests
from base.spider import Spider


class Spider(Spider):
    def getDependence(self):
        return []

    def getName(self):
        return "51短剧"

    def init(self, extend=""):
        self.host = "https://ceiling.sysrycady.com"
        self.ua = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
        self.headers = {"User-Agent": self.ua, "Referer": self.host + "/"}
        self.classes = [
            {"type_id": "ai-duanju", "type_name": "AI成人短剧"},
            {"type_id": "51-yuanchuang", "type_name": "51原创"},
            {"type_id": "ai-manju", "type_name": "AI漫剧"},
            {"type_id": "ai-mogai", "type_name": "AI魔改"},
            {"type_id": "ai-huanlian", "type_name": "AI换脸"},
            {"type_id": "chigua", "type_name": "吃瓜"},
            {"type_id": "ranks/hot", "type_name": "热榜"},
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
        for m in re.finditer(
                r'href="/video/(\d+)/"[^>]*>\s*<img[^>]+data-src="([^"]+)"[^>]+alt="([^"]*)"',
                html):
            vid, pic, name = m.group(1), m.group(2), html_lib.unescape(m.group(3)).strip()
            if vid in seen:
                continue
            seen.add(vid)
            videos.append({"vod_id": vid, "vod_name": name or vid,
                           "vod_pic": pic, "vod_remarks": ""})
        if not videos:
            for m in re.finditer(r'href="/video/(\d+)/"[^>]*title="([^"]*)"', html):
                vid = m.group(1)
                if vid in seen:
                    continue
                seen.add(vid)
                videos.append({"vod_id": vid, "vod_name": html_lib.unescape(m.group(2)).strip() or vid,
                               "vod_pic": "", "vod_remarks": ""})
        return videos

    def homeContent(self, filter):
        return {"class": self.classes, "list": []}

    def homeVideoContent(self):
        return self.categoryContent("ai-duanju", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        url = f"{self.host}/{tid}/" if page <= 1 else f"{self.host}/{tid}/{page}/"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page,
                "limit": len(videos), "total": 9999 if videos else 0}

    def detailContent(self, ids):
        vid = re.sub(r"\D", "", str(ids[0] if isinstance(ids, list) and ids else ids))
        name, pic, desc, eps = "视频", "", "", []
        try:
            r = requests.get(f"{self.host}/api/videos/{vid}", headers=self.headers,
                             timeout=8, verify=False)
            data = (r.json() or {}).get("data") or {}
            name = data.get("title") or name
            pic = data.get("cover") or ""
            desc = data.get("description") or ""
            for ep in data.get("episodes") or []:
                n = ep.get("ep_num")
                if n:
                    eps.append(f"{ep.get('title') or ('第' + str(n) + '集')}${vid}:{n}")
        except Exception:
            pass
        if not eps:
            eps = [f"第1集${vid}:1"]
        return {"list": [{"vod_id": vid, "vod_name": name, "vod_pic": pic,
                          "vod_content": desc, "vod_play_from": "51短剧",
                          "vod_play_url": "#".join(eps)}]}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        url = f"{self.host}/search/video/{urllib.parse.quote(key)}/"
        if page > 1:
            url += f"{page}/"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id).split(":")
        vid = re.sub(r"\D", "", parts[0])
        ep = parts[1] if len(parts) > 1 else "1"
        hdr = {"User-Agent": self.ua, "Referer": f"{self.host}/video/{vid}/"}
        try:
            r = requests.get(f"{self.host}/api/videos/{vid}/play",
                             params={"ep": ep, "page_texts": 0},
                             headers=self.headers, timeout=8, verify=False)
            url = ((r.json() or {}).get("data") or {}).get("video_url") or ""
            if url.startswith("http") and (".m3u8" in url or ".mp4" in url):
                return {"parse": 0, "url": url, "header": hdr}
        except Exception:
            pass
        return {"parse": 1, "url": f"{self.host}/video/{vid}/", "header": hdr}
