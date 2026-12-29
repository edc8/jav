#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 蜂蜜影视（FongMi TV）原生 Python 蜘蛛 - rouAV 肉视频 动态活链反失联自愈正式版 (V5.2)
# 融合：X99发布页Base64反解矩阵、多端点轻量验活自愈、精准标题提取、双层调度302直链穿透

import sys
import os
import re
import json
import base64
import html as html_lib
import urllib.request
import urllib.parse
from urllib.parse import urlparse, quote, unquote
import http.cookiejar
import gzip
import zlib
import ssl
import requests

try:
    from base.spider import Spider as SpiderBase
except ImportError:
    class SpiderBase(object):
        def getCache(self, key): return None
        def setCache(self, key, value): return "fail"
        def delCache(self, key): return "fail"

class Spider(SpiderBase):
    def getDependence(self):
        return []
    def __init__(self):
        super(Spider, self).__init__()
        # 发布导航站双活入口与默认兜底主站
        self.navUrls = ["https://x99dh.cc", "https://x99dh.one"]
        self.defaultHost = "https://rou123.cc"
        self.siteUrl = self.defaultHost
        self.siteName = "rouAV"
        self.tgGroup = "https://t.me/yingshifx1"
        self.brandActor = "🎬 TG群: @yingshifx1"
        self.brandDirector = "🎬 自建影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}

        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE

        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cj),
            urllib.request.HTTPSHandler(context=self.ctx)
        )

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}

        self.siteUrl = self.defaultHost
        return True

    def getName(self):
        return "蝴蝶·肉视频(动态自愈版)"

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd", "index.png"))

    def manualVideoCheck(self):
        return False

    # 核心：复用 X99 导航站 Base64+URL 二次反解与矩阵探测引擎，精准提取 rouAV 活链
    def _refresh_site_url(self):
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate"
        }

        for nav in self.navUrls:
            text = ""
            try:
                req = urllib.request.Request(nav, headers=headers)
                with self.opener.open(req, timeout=8) as resp:
                    raw = resp.read()
                    enc = getattr(resp, "headers", {}).get("Content-Encoding", "")
                    if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                        raw = gzip.decompress(raw)
                    text = raw.decode("utf-8", errors="ignore")
            except urllib.error.HTTPError as e:
                try:
                    raw = e.read()
                    if raw.startswith(b"\x1f\x8b"):
                        raw = gzip.decompress(raw)
                    text = raw.decode("utf-8", errors="ignore")
                except Exception:
                    text = ""
            except Exception:
                continue

            if not text:
                continue

            # 扫描并反解页面内嵌入的长 Base64 数据块
            b64_blocks = re.findall(r'["\']([A-Za-z0-9+/=]{100,})["\']', text)
            for b in b64_blocks:
                try:
                    decoded = base64.b64decode(b).decode("utf-8", errors="ignore")
                    unquoted = urllib.parse.unquote(decoded)
                    if "[" in unquoted and self.siteName.lower() in unquoted.lower():
                        site_list = json.loads(unquoted)
                        for item in site_list:
                            name = item.get("name", "").strip().lower()
                            if name == self.siteName.lower():
                                cand_urls = []
                                main_url = item.get("url", "")
                                if main_url:
                                    cand_urls.append(main_url)
                                for u_obj in item.get("urls", []):
                                    u = u_obj.get("url", "")
                                    if u and u not in cand_urls:
                                        cand_urls.append(u)

                                # 提取根域名并发送轻量验活
                                for c_url in cand_urls:
                                    parsed = urllib.parse.urlparse(c_url)
                                    base = "%s://%s" % (parsed.scheme, parsed.netloc)
                                    chk = self._fetch(base + "/vodtype/7.html", check_host=False)
                                    if chk.get("code") == 200:
                                        self.siteUrl = base
                                        getattr(self, "setCache", lambda k, v: None)("rouav_dynamic_site_url", base)
                                        return True
                except Exception:
                    continue

        return False

    def _fetch(self, target_url, referer="", check_host=True):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": "", "final_url": "", "headers": {}}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        try:
            r = requests.get(target_url, headers={"User-Agent": self._ua,
                             "Referer": referer or (self.siteUrl + "/")},
                             timeout=8, verify=False, allow_redirects=False)
            r.encoding = "utf-8"
            return {"code": r.status_code, "text": r.text, "bytes": r.content,
                    "err": "", "final_url": r.headers.get("Location", r.url),
                    "headers": dict(r.headers)}
        except Exception as e:
            return {"code": -1, "text": "", "bytes": b"", "err": str(e),
                    "final_url": target_url, "headers": {}}

    def homeContent(self, filter):
        result = {
            "class": [
                {"type_name": "国产AV", "type_id": "7"},
                {"type_name": "日本", "type_id": "3"},
                {"type_name": "自拍流出", "type_id": "6"},
                {"type_name": "探花", "type_id": "5"},
                {"type_name": "OnlyFans", "type_id": "4"},
                {"type_name": "其他", "type_id": "1"}
            ]
        }
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        return {"list": []}

    def _parse_card_title(self, a_tag_html, surround_block_html):
        t_attr = re.search(r'(?:title|alt)=["\']([^"\']+)["\']', a_tag_html, re.I)
        if t_attr:
            val = html_lib.unescape(t_attr.group(1)).strip()
            if len(val) > 2 and not re.match(r'^\d+:\d+$', val) and not re.search(r'\d+月\d+日', val):
                return val

        h_tag = re.search(r'<(?:h[2-6]|p|div)[^>]+class=["\'][^"\']*(?:title|name)[^"\']*["\'][^>]*>([\s\S]*?)</(?:h[2-6]|p|div)>', surround_block_html, re.I)
        if h_tag:
            val = re.sub(r'<[^>]+>', '', h_tag.group(1)).strip()
            val = html_lib.unescape(val)
            if val and not re.search(r'\d+月\d+日', val):
                return val

        raw_text = re.sub(r'<[^>]+>', '\n', surround_block_html if surround_block_html else a_tag_html)
        raw_text = html_lib.unescape(raw_text)
        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]

        candidates = []
        for line in lines:
            if re.match(r'^\d+:\d+(?::\d+)?$', line):
                continue
            if re.search(r'\d+月\d+日', line) or " | " in line:
                continue
            if line in ("国产AV", "日本", "自拍流出", "探花", "OnlyFans", "其他", "HD", "高清"):
                continue
            candidates.append(line)

        return candidates[0] if candidates else (lines[0] if lines else "肉视频")

    def categoryContent(self, tid, pg, filter, extend):
        del filter, extend
        slug = str(tid).strip("/")
        page_num = int(pg) if pg else 1
        page_url = "/vodtype/%s-%s.html" % (slug, page_num) if page_num > 1 else ("/vodtype/%s.html" % slug)

        res = self._fetch(self.siteUrl + page_url)
        html = res.get("text", "")

        vod_list = []
        seen_links = set()

        chunks = re.split(r'(?=<div[^>]+class=["\'][^"\']*(?:col-|myui-vodlist__box|item)[^"\']*["\'])', html)
        if len(chunks) <= 1:
            chunks = [html]

        for chunk in chunks:
            link_m = re.search(r'<a[^>]+href=["\'](/vodplay/\d+-[\d-]+?\.html)["\'][^>]*>([\s\S]*?)</a>', chunk, re.I)
            if not link_m:
                continue

            href = link_m.group(1).strip()
            if href in seen_links:
                continue
            seen_links.add(href)

            inner = link_m.group(2)
            pic_m = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+)["\']', chunk, re.I)
            pic_url = pic_m.group(1).strip() if pic_m else ""
            if pic_url.startswith("//"):
                pic_url = "https:" + pic_url

            title = self._parse_card_title(inner, chunk)

            vod_list.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic_url,
                "vod_remarks": "自建影视",
                "style": {"type": "rect", "ratio": 1.78}
            })

        return {
            "page": page_num,
            "pagecount": (page_num + 1) if len(vod_list) >= 15 else page_num,
            "limit": len(vod_list),
            "total": 9999,
            "list": vod_list
        }

    def detailContent(self, ids):
        raw_id = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        play_path = raw_id if raw_id.startswith("/") else ("/" + raw_id)
        target_url = self.siteUrl + play_path

        res = self._fetch(target_url)
        html = res.get("text", "")

        title_m = re.search(r'<h1[^>]*>([\s\S]*?)</h1>', html, re.I)
        if title_m:
            vod_name = re.sub(r'<[^>]+>', '', title_m.group(1)).strip()
        else:
            t_fallback = re.search(r'<title>(.*?)</title>', html, re.I)
            vod_name = t_fallback.group(1).split("-")[0].strip() if t_fallback else "肉视频"

        player_m = re.search(r'<script[^>]*>\s*var\s+player_aaaa\s*=\s*(\{[\s\S]*?\})\s*</script>', html)
        api_route = ""
        if player_m:
            try:
                p_info = json.loads(player_m.group(1))
                b64_url = p_info.get("url", "")
                if b64_url:
                    decoded = base64.b64decode(b64_url).decode("utf-8")
                    url_json = json.loads(decoded)
                    ss = url_json.get("ss", [])
                    if ss and isinstance(ss[0], (list, tuple)) and len(ss[0]) > 1:
                        api_route = ss[0][1]
            except Exception:
                pass

        if not api_route:
            api_match = re.search(r'["\'](/api/v/[a-zA-Z0-9_-]+)["\']', html)
            if api_match:
                api_route = api_match.group(1)

        dispatch_url = (self.siteUrl + api_route) if api_route else target_url
        vod_play_url = "正片$%s" % dispatch_url

        full_desc = (
            "【🔥 官方交流群: %s】\n"
            "【当前动态主站: %s】\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "片名：%s\n"
            "线路：肉视频自愈极速专线，已穿透调度端点支持高速拖拽播放。"
        ) % (self.tgGroup, self.siteUrl, vod_name)

        escaped_desc = full_desc.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        return {
            "list": [{
                "vod_id": raw_id,
                "vod_name": vod_name,
                "vod_pic": "",
                "vod_actor": self.brandActor,
                "vod_director": self.brandDirector,
                "vod_remarks": "自建影视",
                "vod_content": escaped_desc,
                "vod_play_from": "肉视频自愈线",
                "vod_play_url": vod_play_url
            }]
        }

    def playerContent(self, flag, id, vipFlags):
        raw_url = str(id).strip()

        # 双层穿透：/api/v/ -> videoUrl -> 302 鉴权签名 M3U8
        if "/api/v/" in raw_url:
            api_res = self._fetch(raw_url, referer=self.siteUrl + "/")
            try:
                api_json = json.loads(api_res.get("text", "{}"))
                video_url = api_json.get("video", {}).get("videoUrl", "")
                if video_url:
                    hls_res = self._fetch(video_url, referer=self.siteUrl + "/")
                    final_url = hls_res.get("final_url", video_url)
                    headers_dict = hls_res.get("headers", {})

                    if final_url == video_url:
                        loc = headers_dict.get("Location") or headers_dict.get("location")
                        if loc:
                            final_url = loc if loc.startswith("http") else urllib.parse.urljoin(video_url, loc)

                    return {
                        "parse": 0,
                        "playUrl": "",
                        "url": final_url,
                        "header": {
                            "User-Agent": self._ua,
                            "Referer": self.siteUrl + "/"
                        },
                        "position": 1
                    }
            except Exception:
                pass

        return {
            "parse": 0 if (".m3u8" in raw_url or ".mp4" in raw_url) else 1,
            "playUrl": "",
            "url": raw_url,
            "header": {
                "User-Agent": self._ua,
                "Referer": self.siteUrl + "/"
            },
            "position": 1
        }

    def searchContent(self, key, quick, pg="1"):
        page_num = int(pg) if pg else 1
        query_encoded = quote(key)
        search_path = "/vod/search/page/%s/wd/%s.html" % (page_num, query_encoded)
        res = self._fetch(self.siteUrl + search_path)
        html = res.get("text", "")

        vod_list = []
        seen_links = set()

        chunks = re.split(r'(?=<div[^>]+class=["\'][^"\']*(?:col-|myui-vodlist__box|item)[^"\']*["\'])', html)
        if len(chunks) <= 1:
            chunks = [html]

        for chunk in chunks:
            link_m = re.search(r'<a[^>]+href=["\'](/vodplay/\d+-[\d-]+?\.html)["\'][^>]*>([\s\S]*?)</a>', chunk, re.I)
            if not link_m:
                continue

            href = link_m.group(1).strip()
            if href in seen_links:
                continue
            seen_links.add(href)

            inner = link_m.group(2)
            pic_m = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+)["\']', chunk, re.I)
            pic_url = ""
            if pic_m:
                pic_url = pic_m.group(1).strip()
                if pic_url.startswith("//"):
                    pic_url = "https:" + pic_url

            title = self._parse_card_title(inner, chunk)

            vod_list.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic_url,
                "vod_remarks": "自建影视",
                "style": {"type": "rect", "ratio": 1.78}
            })

        return {
            "page": page_num,
            "pagecount": (page_num + 1) if len(vod_list) >= 15 else page_num,
            "limit": len(vod_list),
            "total": 9999,
            "list": vod_list
        }

    def action(self, action):
        if action == "toast":
            return {"msg": "当前有效主站: %s" % self.siteUrl}
        return {"msg": "ok"}

    def liveContent(self):
        return ""

    def localProxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def destroy(self):
        self.options = {}