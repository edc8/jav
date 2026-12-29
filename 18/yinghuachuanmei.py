# -*- coding: utf-8 -*-
# 樱花传媒: 旧域名 x3av.com 已成 EmpireCMS 占位页; 2026-12-29 探站新域名
# zkqs.yhcm4.beauty (yhcm 系, 永久发布页 krr.lkhsi.com/s/), MacCMS 结构
# 分类 /cn/home/web/index.php/vod/type/id/{tid}.html, 分页 .../id/{tid}/page/{pg}.html
# 列表条目直达 /vod/play/id/{id}/sid/1/nid/1.html, 播放页 player_data.url 为 m3u8
import json
import re
import urllib.parse

import requests
from base.spider import Spider


class Spider(Spider):
    def getDependence(self):
        return []

    def getName(self):
        return "樱花传媒"

    def init(self, extend=""):
        self.host = "https://zkqs.yhcm4.beauty"
        self.base = self.host + "/cn/home/web/index.php"
        self.ua = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
        self.headers = {"User-Agent": self.ua, "Referer": self.host + "/"}
        self.classes = [
            {"type_id": "21", "type_name": "国产大片"},
            {"type_id": "20", "type_name": "华语自拍"},
            {"type_id": "26", "type_name": "无码专区"},
            {"type_id": "25", "type_name": "名优中字"},
            {"type_id": "27", "type_name": "女优精品"},
            {"type_id": "36", "type_name": "伦理影片"},
            {"type_id": "22", "type_name": "门事件"},
            {"type_id": "23", "type_name": "酒店探花"},
            {"type_id": "29", "type_name": "性感人妻"},
            {"type_id": "30", "type_name": "嫩妹少女"},
            {"type_id": "31", "type_name": "侵犯乱伦"},
            {"type_id": "28", "type_name": "制服诱惑"},
            {"type_id": "24", "type_name": "直播大秀"},
            {"type_id": "37", "type_name": "明星换脸"},
            {"type_id": "38", "type_name": "精选AI短剧"},
            {"type_id": "34", "type_name": "欧美无码"},
            {"type_id": "32", "type_name": "多人淫乱"},
            {"type_id": "33", "type_name": "另类重口"},
            {"type_id": "35", "type_name": "成人动漫"},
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
            r'<a[^>]+href="[^"]*/vod/play/id/(\d+)/sid/\d+/nid/\d+\.html"[^>]*title="([^"]*)"[^>]*>(.*?)</a>',
            html, re.S):
            vid, name, block = m.group(1), m.group(2).strip(), m.group(3)
            if vid in seen:
                continue
            seen.add(vid)
            pic = ""
            pm = re.search(r'<img[^>]+src="([^"]+)"', block)
            if pm:
                pic = pm.group(1)
            videos.append({"vod_id": vid, "vod_name": name or vid,
                           "vod_pic": pic, "vod_remarks": ""})
        return videos

    def homeContent(self, filter):
        return {"class": self.classes, "list": []}

    def homeVideoContent(self):
        return self.categoryContent("21", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        if page <= 1:
            url = f"{self.base}/vod/type/id/{tid}.html"
        else:
            url = f"{self.base}/vod/type/id/{tid}/page/{page}.html"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page,
                "limit": len(videos), "total": 9999 if videos else 0}

    def detailContent(self, ids):
        vid = str(ids[0] if isinstance(ids, list) and ids else ids)
        return {"list": [{"vod_id": vid, "vod_name": "视频", "vod_pic": "",
                          "vod_play_from": "樱花传媒",
                          "vod_play_url": f"正片${vid}"}]}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        url = f"{self.base}/vod/search.html?wd={urllib.parse.quote(key)}"
        if page > 1:
            url += f"&page={page}"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": page, "pagecount": 999 if videos else page}

    def playerContent(self, flag, id, vipFlags):
        vid = re.sub(r"\D", "", str(id))
        play_page = f"{self.base}/vod/play/id/{vid}/sid/1/nid/1.html"
        hdr = {"User-Agent": self.ua, "Referer": play_page}
        html = self._get(play_page)
        m = re.search(r"player_data\s*=\s*(\{.*?\})\s*</script>", html, re.S)
        if m:
            try:
                data = json.loads(m.group(1))
                url = (data.get("url") or "").strip()
                if url.startswith("http") and (".m3u8" in url or ".mp4" in url):
                    return {"parse": 0, "url": url, "header": hdr}
            except Exception:
                pass
        m = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html.replace("\\/", "/"))
        if m:
            return {"parse": 0, "url": m.group(0).strip(), "header": hdr}
        return {"parse": 1, "url": play_page, "header": hdr}
