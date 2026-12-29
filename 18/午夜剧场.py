#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import re
import json
import base64
import html as html_lib
import urllib.request
import urllib.parse
import http.cookiejar
import gzip
import zlib
import ssl
import requests

try:
    from base.spider import Spider as SpiderBase
except ImportError:
    class SpiderBase(object):
        pass


class Spider(SpiderBase):
    def getDependence(self):
        return []
    def homeVideoContent(self):
        return {'list': []}
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://hzvv.wyjc9.xyz"
        self.tgGroup = "https://t.me/tvshare23"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._ua = "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"

        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        try:
            self.ctx.set_ciphers('DEFAULT@SECLEVEL=1')
        except Exception:
            pass

        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cj),
            urllib.request.HTTPSHandler(context=self.ctx)
        )

    def init(self, extend=""):
        return True

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts"))

    def manualVideoCheck(self):
        return False

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {"code": 0, "text": "", "err": "URL 为空"}
        if target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        try:
            sess = getattr(self, "_sess", None) or requests.Session()
            self._sess = sess
            r = sess.get(target_url, headers={"User-Agent": self._ua, "Referer": referer or (self.siteUrl + "/")}, timeout=8, verify=False)
            if r.status_code == 429:
                import time as _t; _t.sleep(1.5)
                r = sess.get(target_url, headers={"User-Agent": self._ua, "Referer": referer or (self.siteUrl + "/")}, timeout=8, verify=False)
            r.encoding = "utf-8"
            return {"code": r.status_code, "text": r.text if r.status_code == 200 else "", "err": ""}
        except Exception as e:
            return {"code": -1, "text": "", "err": str(e)}

    def _unesc(self, s):
        return html_lib.unescape(s or "").strip()

    def homeContent(self, *args, **kwargs):
        return {
            "class": [
                {"type_name": "国产实拍", "type_id": "/vodtype/20.html"},
                {"type_name": "传媒剧情", "type_id": "/vodtype/21.html"},
                {"type_name": "网曝门", "type_id": "/vodtype/22.html"},
                {"type_name": "约炮实拍", "type_id": "/vodtype/23.html"},
                {"type_name": "网红大秀", "type_id": "/vodtype/24.html"},
                {"type_name": "高清中字", "type_id": "/vodtype/25.html"},
                {"type_name": "高清无码", "type_id": "/vodtype/26.html"},
                {"type_name": "日韩精品", "type_id": "/vodtype/27.html"},
                {"type_name": "角色扮演", "type_id": "/vodtype/28.html"},
                {"type_name": "少妇熟女", "type_id": "/vodtype/29.html"},
                {"type_name": "巨乳少女", "type_id": "/vodtype/30.html"},
                {"type_name": "重口调教", "type_id": "/vodtype/32.html"},
                {"type_name": "欧美风情", "type_id": "/vodtype/33.html"},
                {"type_name": "激情动漫", "type_id": "/vodtype/34.html"},
                {"type_name": "三级伦理", "type_id": "/vodtype/35.html"},
                {"type_name": "AI短剧", "type_id": "/vodtype/36.html"}
            ]
        }

    def categoryContent(self, tid, pg, *args, **kwargs):
        target_url = "%s%s" % (self.siteUrl, tid if tid.startswith("/") else ("/" + tid))
        if int(pg) > 1:
            target_url = target_url.replace(".html", "-%s.html" % pg)

        res = self._fetch(target_url)
        html_text = res.get("text", "")

        blocks = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*title=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', html_text, re.I)
        
        videos = []
        for href, title, inner_html in blocks:
            clean_title = title.strip()
            if clean_title in ("午夜剧场", "首页", "导航") or not clean_title:
                continue
            if "http" in href and self.siteUrl not in href:
                continue
            if "vodtype" in href or "label" in href:
                continue
            
            clean_url = href if href.startswith("http") else (self.siteUrl + (href if href.startswith("/") else "/" + href))
            
            payload = {"url": clean_url, "name": clean_title}
            safe_id = "v_" + base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8").rstrip("=")
            
            pic_match = re.search(r'data-(?:src|original)=["\']([^"\']+)["\']', inner_html, re.I)
            if not pic_match:
                pic_match = re.search(r'src=["\']([^"\']+)["\']', inner_html, re.I)
            
            pic_url = pic_match.group(1) if pic_match else ""
            if pic_url and not pic_url.startswith("http"):
                pic_url = self.siteUrl + (pic_url if pic_url.startswith("/") else "/" + pic_url)

            if any(v["vod_id"] == safe_id for v in videos):
                continue
            videos.append({
                "vod_id": safe_id,
                "vod_name": clean_title,
                "vod_pic": pic_url if pic_url else "https://dummyimage.com/400x600/1a1a1a/ffffff.png&text=VOD",
                "vod_remarks": "高清"
            })


        return {
            "page": int(pg),
            "pagecount": 99,
            "limit": 20,
            "total": 999,
            "list": videos
        }

    def detailContent(self, ids):
        raw_id = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        real_url = self.siteUrl
        vod_name = "视频详情"
        
        try:
            if raw_id.startswith("v_") and raw_id != "v_empty":
                b64_str = raw_id[2:]
                pad = len(b64_str) % 4
                if pad:
                    b64_str += "=" * (4 - pad)
                decoded_bytes = base64.urlsafe_b64decode(b64_str.encode("utf-8"))
                try:
                    payload = json.loads(decoded_bytes.decode("utf-8"))
                    if isinstance(payload, dict):
                        real_url = payload.get("url", self.siteUrl)
                        vod_name = payload.get("name", "视频详情")
                    else:
                        real_url = decoded_bytes.decode("utf-8")
                except Exception:
                    real_url = decoded_bytes.decode("utf-8")
        except Exception:
            pass

        vod_pic = ""
        play_url_str = "在线播放$%s" % real_url

        try:
            res = self._fetch(real_url)
            html_text = res.get("text", "")

            pic_match = re.search(r'<img[^>]+class=["\'][^"\']*vod-img[^"\']*["\'][^>]+src=["\']([^"\']+)["\']', html_text, re.I)
            if not pic_match:
                pic_match = re.search(r'<img[^>]+src=["\']([^"\']+\.(?:jpg|png|webp)[^"\']*)["\']', html_text, re.I)
            if pic_match:
                vod_pic = pic_match.group(1)
                if vod_pic and not vod_pic.startswith("http"):
                    vod_pic = self.siteUrl + (vod_pic if vod_pic.startswith("/") else "/" + vod_pic)

            play_urls = []
            for mu in re.findall(r'<textarea[^>]*>(https?://[^<\s]+\.m3u8[^<\s]*)</textarea>', html_text, re.I):
                play_urls.append("正片$" + html_lib.unescape(mu.strip()))
            if not play_urls:
                mm = re.search(r'(https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*)', html_text, re.I)
                if mm:
                    play_urls.append("正片$" + mm.group(1))
            play_links = re.findall(r'<a[^>]+href=["\']([^"\']*?/vodplay/[^"\']+)["\'][^>]*>([\s\S]*?)</a>', html_text, re.I)
            for p_href, p_title in (play_links if not play_urls else []):
                clean_p_title = self._unesc(re.sub(r'<[^>]+>', '', p_title))
                play_urls.append("%s$%s" % (clean_p_title if clean_p_title else "正片", p_href if p_href.startswith("http") else self.siteUrl + p_href))

            if not play_urls:
                m3u8_matches = re.findall(r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']', html_text, re.I)
                for idx, m_url in enumerate(m3u8_matches):
                    play_urls.append("线路%d$%s" % (idx + 1, m_url))

            if play_urls:
                play_url_str = "#".join(play_urls)
        except Exception:
            pass

        custom_notice = "【💡 温馨提示：视频加载如遇卡顿请尝试切换线路或快进。】"
        group_info = "【🔥 官方交流群: %s】" % self.tgGroup
        vod_content = "%s\n\n%s\n\n详情页地址: %s" % (group_info, custom_notice, real_url)
        escaped_content = vod_content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        return {
            "list": [{
                "vod_id": raw_id,
                "vod_name": vod_name,
                "vod_pic": vod_pic,
                "vod_actor": self.brandActor,
                "vod_director": self.brandDirector,
                "vod_remarks": "高清正片",
                "vod_content": escaped_content,
                "vod_play_from": "蝴蝶影视",
                "vod_play_url": play_url_str
            }]
        }

    def playerContent(self, flag, id, vipFlags):
        stream_url = str(id).strip()
        if not self.isVideoFormat(stream_url):
            try:
                res = self._fetch(stream_url)
                html_text = res.get("text", "")
                player_match = re.search(r'var\s+player_aaaa\s*=\s*(\{.*?\});', html_text, re.S)
                if player_match:
                    p_json = json.loads(player_match.group(1))
                    raw_url = p_json.get("url", "")
                    encrypt = p_json.get("encrypt", 0)
                    if encrypt == 1:
                        raw_url = urllib.parse.unquote(raw_url)
                    elif encrypt == 2:
                        pad = len(raw_url) % 4
                        if pad:
                            raw_url += "=" * (4 - pad)
                        raw_url = urllib.parse.unquote(base64.b64decode(raw_url.encode("utf-8")).decode("utf-8"))
                    if raw_url and self.isVideoFormat(raw_url):
                        stream_url = raw_url
                
                if not self.isVideoFormat(stream_url):
                    m_match = re.search(r'<textarea[^>]*>(https?://[^<\s]+\.m3u8[^<\s]*)</textarea>', html_text, re.I) or re.search(r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']', html_text, re.I)
                    if m_match:
                        stream_url = m_match.group(1)
            except Exception:
                pass

        is_media = self.isVideoFormat(stream_url)
        return {
            "parse": 0 if is_media else 1,
            "playUrl": "",
            "url": stream_url if stream_url.startswith("http") else self.siteUrl + "/" + stream_url.lstrip("/"),
            "header": {"User-Agent": self._ua, "Referer": self.siteUrl + "/"}
        }

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if str(pg).isdigit() else 1
        url = "%s/s/index.html?wd=%s" % (self.siteUrl, urllib.parse.quote(str(key)))
        if page > 1:
            url = "%s/s/index_%d.html?wd=%s" % (self.siteUrl, page, urllib.parse.quote(str(key)))
        html_text = self._fetch(url).get("text", "")
        videos = []
        seen = set()
        for href, title, inner in re.findall(r'<a[^>]+href=["\'](/\d+\.html)["\'][^>]*title=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', html_text, re.I):
            if href in seen:
                continue
            seen.add(href)
            pic_m = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+)["\']', inner, re.I)
            payload = {"url": self.siteUrl + href, "name": title.strip()}
            safe_id = "v_" + base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8").rstrip("=")
            videos.append({"vod_id": safe_id, "vod_name": title.strip(),
                           "vod_pic": pic_m.group(1) if pic_m else "", "vod_remarks": "高清"})
        if not videos:  # h5 title-link fallback
            for href, title in re.findall(r'<h5[^>]*>\s*<a[^>]*href=["\'](/\d+\.html)["\'][^>]*>([^<]+)</a>', html_text, re.I):
                if href in seen:
                    continue
                seen.add(href)
                payload = {"url": self.siteUrl + href, "name": title.strip()}
                safe_id = "v_" + base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8").rstrip("=")
                videos.append({"vod_id": safe_id, "vod_name": title.strip(), "vod_pic": "", "vod_remarks": "高清"})
        return {"page": page, "pagecount": page + 1 if videos else page, "limit": len(videos), "total": len(videos), "list": videos}