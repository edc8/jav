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
        def init(self, extend=""):
            pass


class Spider(SpiderBase):
    def getDependence(self):
        return []
    def __init__(self):
        super(Spider, self).__init__()
        # cedgwc.ydg9.skin 现跳转到 qjnl.ydg3.beauty（2026-12-28 真实IP核对）
        self.rawSite = "https://qjnl.ydg3.beauty"
        self.siteUrl = "https://qjnl.ydg3.beauty"
        self.HOST = self.siteUrl
        self._enc_group = "aHR0cHM6Ly90Lm1lL3R2c2hhcmUyMw=="
        self._enc_actor = "J+OiqOeahOivkee7n+S9n+S4gQ=="
        self._enc_director = "J+OiqOWPsuS6uuS8lw=="
        self.tgGroup = self._dec(self._enc_group) or "https://t.me/tvshare23"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"

        self.ua = "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
        
        self.classes = [
            {"type_id": "20", "type_name": "国产视频"},
            {"type_id": "21", "type_name": "日韩有码"},
            {"type_id": "22", "type_name": "日韩无码"},
            {"type_id": "23", "type_name": "制服学生"},
            {"type_id": "24", "type_name": "动漫卡通"},
            {"type_id": "25", "type_name": "欧美变态"},
            {"type_id": "26", "type_name": "三级伦理"},
        ]
        self.filters = {}
        for c in self.classes:
            self.filters[c["type_id"]] = []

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

    def _dec(self, b64_str):
        try:
            pad = len(b64_str) % 4
            if pad:
                b64_str += "=" * (4 - pad)
            return base64.b64decode(b64_str.encode("utf-8")).decode("utf-8")
        except Exception:
            return ""

    def init(self, extend=""):
        try:
            if extend:
                ext = json.loads(extend) if isinstance(extend, str) else extend
                if ext.get("siteUrl"):
                    self.siteUrl = ext["siteUrl"].rstrip("/")
                    self.rawSite = self.siteUrl
                    self.HOST = self.siteUrl
        except Exception:
            pass
        return True

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts"))

    def manualVideoCheck(self):
        return True

    def _get(self, url, referer=None):
        try:
            sess = getattr(self, "_sess", None) or requests.Session()
            self._sess = sess
            r = sess.get(url, headers={"User-Agent": self.ua, "Referer": referer or (self.siteUrl + "/")}, timeout=8, verify=False)
            if r.status_code == 429:
                import time as _t; _t.sleep(1.5)
                r = sess.get(url, headers={"User-Agent": self.ua, "Referer": referer or (self.siteUrl + "/")}, timeout=8, verify=False)
            self._last_url = r.url
            return r.text if r.status_code == 200 else ""
        except Exception:
            return ""

    def _url(self, path):
        if path.startswith("http"):
            return path
        if path == "/":
            return self.siteUrl + "/"
        if path.startswith("/"):
            return self.rawSite + path
        return self.siteUrl + "/" + path

    def _unesc(self, s):
        try:
            return html_lib.unescape(s or "").strip()
        except Exception:
            return (s or "").strip()

    def _parse(self, html):
        if not html:
            return []
        covers = {}
        for m in re.finditer(r'href="/(\d+)\.html"[^>]*style="background-image:\s*url\([\'"]?([^\'")]+)', html):
            covers.setdefault(m.group(1), m.group(2))
        result = []
        seen = set()
        for m in re.finditer(r'<h6[^>]*>\s*<a[^>]*href="/(\d+)\.html"[^>]*>([^<]+)</a>', html):
            vid, title = m.group(1), m.group(2).strip()
            if vid in seen or not title:
                continue
            seen.add(vid)
            clean_url = self._url("/%s.html" % vid)
            safe_id = "v_" + base64.urlsafe_b64encode(clean_url.encode("utf-8")).decode("utf-8").rstrip("=")
            result.append({"vod_id": safe_id, "vod_name": self._unesc(title),
                           "vod_pic": covers.get(vid, ""), "vod_remarks": "高清正片"})
        if not result:  # search pages may lack h6: title links with text
            for m in re.finditer(r'<a[^>]*href="/(\d+)\.html"[^>]*>([^<]{4,})</a>', html):
                vid, title = m.group(1), m.group(2).strip()
                if vid in seen:
                    continue
                seen.add(vid)
                clean_url = self._url("/%s.html" % vid)
                safe_id = "v_" + base64.urlsafe_b64encode(clean_url.encode("utf-8")).decode("utf-8").rstrip("=")
                result.append({"vod_id": safe_id, "vod_name": self._unesc(title),
                               "vod_pic": covers.get(vid, ""), "vod_remarks": "高清正片"})
        return result

    def _pagecount(self, html, prefix):
        if not html:
            return 1
        m = re.search(r'href="(' + re.escape(prefix) + r'[^"]*)"[^>]*>\s*尾页', html)
        if m:
            n = re.search(r'[/-](\d+)\.html', m.group(1))
            if n:
                return int(n.group(1))
        nums = re.findall(r'href="' + re.escape(prefix) + r'[^\"]*[/-](\d+)\.html"', html)
        if nums:
            return max(int(x) for x in nums)
        return 1

    def _abs(self, url, base=""):
        url = (url or "").strip().replace("\\/", "/")
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("http"):
            return url
        return urllib.parse.urljoin(base or (self.rawSite + "/"), url)

    def _extract_media(self, text):
        if not text:
            return ""
        text = text.replace("\\/", "/")
        tm = re.search(r'<textarea[^>]*>(https?://[^<\s]+\.(?:m3u8|mp4)[^<\s]*)</textarea>', text, re.I)
        if tm:
            return html_lib.unescape(tm.group(1).strip())
        # 苹果CMS player_aaaa: url 字段, encrypt 1=URL编码 2=base64+URL编码
        pm = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*(?:;|</script>)', text, re.S)
        if pm:
            try:
                data = json.loads(pm.group(1))
                u = str(data.get("url") or "")
                enc = str(data.get("encrypt") or "0")
                if enc == "2" and u:
                    u = base64.b64decode(u).decode("utf-8", "ignore")
                if enc in ("1", "2") and u:
                    u = urllib.parse.unquote(u)
                if u and (".m3u8" in u or ".mp4" in u):
                    return self._abs(u)
            except Exception:
                pass
        for pat in (
            r"rawUrl\s*=\s*['\"]([^'\"]+\.m3u8[^'\"]*)['\"]",
            r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']',
            r'["\'](//[^"\']+\.m3u8[^"\']*)["\']',
            r'["\'](https?://[^"\']+\.mp4[^"\']*)["\']',
        ):
            m = re.search(pat, text, re.I)
            if m:
                return self._abs(html_lib.unescape(m.group(1)))
        for cand in re.findall(r'[A-Za-z0-9+/=_-]{40,}', text):
            try:
                dec = base64.b64decode(cand + "=" * (-len(cand) % 4)).decode("utf-8", "ignore")
            except Exception:
                continue
            if ".m3u8" in dec or ".mp4" in dec:
                mm = re.search(r'https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\'<>]*', dec)
                if mm:
                    return mm.group(0)
        return ""

    def _resolve_play_url(self, detail_url, html_text):
        # 详情阶段只做本地解析，不额外发请求，避免详情超时变空；
        # 抓不到直链就给播放页地址，播放时再提取/嗅探
        media = self._extract_media(html_text)
        if media:
            return media
        m = re.search(r'href=["\']([^"\']*vodplay/[^"\']+)["\']', html_text or "", re.I)
        if m:
            return self._abs(html_lib.unescape(m.group(1)), detail_url)
        id_m = re.search(r'/(\d+)\.html', detail_url or "")
        if id_m:
            return "%s/vodplay/%s/1/1.html" % (self.rawSite, id_m.group(1))
        return detail_url

    def homeContent(self, *args, **kwargs):
        return {"class": self.classes, "filters": self.filters, "list": []}

    def homeVideoContent(self, *args, **kwargs):
        html = self._get(self._url("/vodtype/20.html"), referer=self.siteUrl + "/")
        lst = self._parse(html)[:24]
        return {"page": 1, "pagecount": 1, "limit": len(lst), "total": len(lst), "list": lst}

    def categoryContent(self, *args, **kwargs):
        tid = str(args[0]) if len(args) > 0 else "20"
        try:
            p = int(args[1]) if len(args) > 1 else 1
        except Exception:
            p = 1
        
        if p <= 1:
            url = self._url("/vodtype/%s.html" % tid)
        else:
            url = self._url("/vodtype/%s-%s.html" % (tid, p))
        
        html = self._get(url, referer=self.siteUrl + "/")
        lst = self._parse(html)
        pc = self._pagecount(html, "/vodtype/%s" % tid)
        return {"page": p, "pagecount": pc, "limit": 72, "total": pc * 72, "list": lst}

    def detailContent(self, ids, *args, **kwargs):
        if isinstance(ids, str):
            vid_list = [ids]
        elif isinstance(ids, (list, tuple)):
            vid_list = list(ids)
        else:
            vid_list = [str(ids)]

        result = []
        for raw_item in vid_list:
            try:
                if str(raw_item).startswith("v_"):
                    b64_str = raw_item[2:]
                    pad = len(b64_str) % 4
                    if pad:
                        b64_str += "=" * (4 - pad)
                    detail_url = base64.urlsafe_b64decode(b64_str.encode("utf-8")).decode("utf-8")
                else:
                    detail_url = self._url("/%s.html" % raw_item)

                html = self._get(detail_url, referer=self.siteUrl + "/")
                if not html:
                    id_m = re.search(r'/(\d+)\.html', detail_url)
                    play = "%s/vodplay/%s/1/1.html" % (self.rawSite, id_m.group(1)) if id_m else detail_url
                    result.append({"vod_id": str(raw_item), "vod_name": "正片视频", "vod_pic": "",
                                   "vod_play_from": "高清线路", "vod_play_url": "正片高清$" + play})
                    continue

                title = ""
                tm = re.search(r'<div class="song-info"[^>]*>\s*<h3>(.*?)</h3>', html, re.DOTALL)
                if tm:
                    title = re.sub(r'<[^>]+>', '', tm.group(1)).strip()
                else:
                    pt = re.search(r'<title>(.*?)</title>', html)
                    if pt:
                        title = pt.group(1).split("-")[0].strip()

                pic = ""
                pm = re.search(r'background-image:\s*url\([\'"]?([^\'")]+)', html)
                if pm:
                    pic = pm.group(1)

                # 直链 -> iframe -> 播放页 -> 壳嗅探兜底，不再因抓不到直链丢弃详情
                final_detail_url = getattr(self, "_last_url", "") or detail_url
                try:
                    play_target = self._resolve_play_url(final_detail_url, html)
                except Exception:
                    play_target = final_detail_url
                play_url = "正片高清$" + play_target

                raw_content_m = re.search(r'简介：(.*?)</p>', html)
                raw_content = raw_content_m.group(1) if raw_content_m else ""
                clean_content = self._unesc(re.sub(r'<[^>]+>', '', raw_content)).strip()
                
                custom_notice = "【💡 温馨提示：视频加载如遇卡顿请尝试切换线路或快进。】"
                group_info = "【🔥 官方交流群: %s】" % self.tgGroup
                
                if clean_content:
                    vod_content = "%s\n\n%s\n\n%s" % (group_info, custom_notice, clean_content)
                else:
                    vod_content = "%s\n\n%s\n\n暂无详细简介，欢迎加入TG群获取最新资源！" % (group_info, custom_notice)

                escaped_desc = vod_content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

                result.append({
                    "vod_id": str(raw_item),
                    "vod_name": self._unesc(title),
                    "vod_pic": pic,
                    "vod_actor": self.brandActor,
                    "vod_director": self.brandDirector,
                    "vod_remarks": "高清直连",
                    "vod_content": escaped_desc,
                    "vod_play_from": "高清线路",
                    "vod_play_url": play_url,
                })
            except Exception:
                continue
        return {"list": result}

    def playerContent(self, flag, id, vipFlags, *args, **kwargs):
        stream_url = self._abs(str(id).strip())
        is_media = any(k in stream_url.lower() for k in (".m3u8", ".mp4", ".flv", ".mkv"))
        if not is_media and stream_url:
            media = self._extract_media(self._get(stream_url, referer=self.rawSite + "/"))
            if media:
                stream_url = media
                is_media = True
        return {
            # 直链直接播；播放页/iframe 页交给壳嗅探
            "parse": 0 if is_media else 1,
            "jx": 0,
            "url": stream_url,
            "format": "application/x-mpegURL" if is_media else "",
            "header": {
                "User-Agent": self.ua,
                "Referer": self.rawSite + "/",
            },
        }

    def searchContent(self, *args, **kwargs):
        wd = str(args[0]) if len(args) > 0 else ""
        p = 1
        if len(args) >= 2:
            try:
                p = int(args[1])
            except Exception:
                pass
        if len(args) >= 3:
            try:
                p = int(args[2])
            except Exception:
                pass
        
        ew = urllib.parse.quote(wd)
        if p <= 1:
            url = self._url("/s/index.html?wd=%s" % ew)
        else:
            url = self._url("/s/%s/page/%s.html" % (ew, p))
        
        html = self._get(url, referer=self.siteUrl + "/")
        lst = self._parse(html)
        pc = self._pagecount(html, "/s/%s/page" % ew)
        return {"page": p, "pagecount": pc, "limit": 72, "total": pc * 72, "list": lst}