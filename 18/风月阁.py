# -*- coding: utf-8 -*-
# 风月阁 - 蜂蜜(FongMi)/TVBox Python 点播源
# 站点: https://qjnl.ydg3.beauty （原 cedgwc.ydg9.skin 跳转至此，2026-12-28 真实IP核对）
import re
import json
import gzip
import base64
import html as html_lib
import urllib.parse
import urllib.request

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.host = "https://qjnl.ydg3.beauty"
        self.ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
        self.classes = [
            {"type_id": "20", "type_name": "国产视频"},
            {"type_id": "21", "type_name": "日韩有码"},
            {"type_id": "22", "type_name": "日韩无码"},
            {"type_id": "23", "type_name": "制服学生"},
            {"type_id": "24", "type_name": "动漫卡通"},
            {"type_id": "25", "type_name": "欧美变态"},
            {"type_id": "26", "type_name": "三级伦理"},
        ]

    def getName(self):
        return "风月阁"

    def init(self, extend=""):
        try:
            ext = json.loads(extend) if isinstance(extend, str) and extend else extend
            if isinstance(ext, dict) and ext.get("host"):
                self.host = str(ext["host"]).rstrip("/")
        except Exception:
            pass

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return "abc90.com" in low or any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        # 媒体地址由父页面JS传给xgplayer, 嗅探时用 isVideoFormat 自定义判断
        return True

    # ---------- 工具 ----------
    def _fetch(self, url, referer=None):
        try:
            headers = {
                "User-Agent": self.ua,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": referer or (self.host + "/"),
            }
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data.decode("utf-8", errors="ignore")
        except Exception:
            return ""

    def _fetch_page(self, url):
        page = self._fetch(url)
        if not re.search(r'href="/\d+\.html"', page or ""):
            mobile = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
            old_ua, self.ua = self.ua, mobile
            try:
                retry = self._fetch(url)
            finally:
                self.ua = old_ua
            if re.search(r'href="/\d+\.html"', retry or ""):
                return retry
        return page

    def _abs(self, url, base=None):
        url = (url or "").strip().replace("\\/", "/")
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("http"):
            return url
        return urllib.parse.urljoin(base or (self.host + "/"), url)

    @staticmethod
    def _text(s):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _parse_list(self, page):
        """探站结构: 封面链接(空文字, CSS背景图) + h6 内同 href 标题链接。
        不要求封面必须在链接标签里, 封面从条目附近的背景图/img 里找, 找不到也保留条目。"""
        if not page:
            return []
        result, seen, prev_end = [], set(), 0
        for m in re.finditer(r'<a\s+[^>]*href="/(\d+)\.html"[^>]*>([^<]+)</a>', page):
            vid, name = m.group(1), self._text(m.group(2))
            if vid in seen or not name:
                continue
            seen.add(vid)
            window = page[max(prev_end, m.start() - 800):m.start()]
            prev_end = m.end()
            pic = ""
            for pat in (r"background(?:-image)?\s*:\s*url\(['\"]?([^'\")]+)",
                        r'data-(?:src|original)=["\']([^"\']+)',
                        r'<img[^>]+src=["\']([^"\']+)'):
                hits = re.findall(pat, window, re.I)
                if hits:
                    pic = hits[-1]
                    break
            result.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": self._abs(pic) if pic else "",
                "vod_remarks": "高清",
            })
        return result

    @staticmethod
    def _pagecount(page, prefix):
        if not page:
            return 1
        m = re.search(r'href="(' + re.escape(prefix) + r'[^"]*)"[^>]*>\s*尾页', page)
        if m:
            n = re.search(r"[/-](\d+)\.html", m.group(1))
            if n:
                return int(n.group(1))
        nums = re.findall(r'href="' + re.escape(prefix) + r'[^\"]*[/-](\d+)\.html"', page)
        return max((int(x) for x in nums), default=1)

    def _extract_media(self, page):
        """从页面提取直链: player_aaaa / rawUrl / 裸m3u8|mp4 / base64编码的直链。
        多个候选时优先 abc90 媒体域名（探站水印 gcd.abc90.com）。"""
        if not page:
            return ""
        page = page.replace("\\/", "/")
        pm = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*(?:;|</script>)", page, re.S)
        if pm:
            try:
                data = json.loads(pm.group(1))
                url = str(data.get("url") or "")
                enc = str(data.get("encrypt") or "0")
                if enc == "2" and url:
                    url = base64.b64decode(url).decode("utf-8", "ignore")
                if enc in ("1", "2") and url:
                    url = urllib.parse.unquote(url)
                if ".m3u8" in url or ".mp4" in url:
                    return self._abs(url)
            except Exception:
                pass
        candidates = []
        for text in (page, urllib.parse.unquote(page)):
            candidates += re.findall(r"https?://[^\s\"\'<>]+\.(?:m3u8|mp4)[^\s\"\'<>]*", text, re.I)
            candidates += ["https:" + u for u in
                           re.findall(r"(//[^\s\"\'<>]+\.(?:m3u8|mp4)[^\s\"\'<>]*)", text, re.I)]
        # base64 藏的直链
        for blob in re.findall(r"[A-Za-z0-9+/=]{40,}", page):
            try:
                decoded = base64.b64decode(blob + "=" * (-len(blob) % 4)).decode("utf-8", "ignore")
            except Exception:
                continue
            candidates += re.findall(r"https?://[^\s\"\'<>]+\.(?:m3u8|mp4)[^\s\"\'<>]*", decoded, re.I)
        candidates = [html_lib.unescape(c) for c in dict.fromkeys(candidates)]
        if not candidates:
            return ""
        candidates.sort(key=lambda u: ("abc90.com" not in u, -len(u)))
        return self._abs(candidates[0])

    # ---------- 蜂蜜接口 ----------
    def homeContent(self, filter):
        return {"class": self.classes, "filters": {}}

    def homeVideoContent(self):
        page = self._fetch_page(self.host + "/vodtype/20.html")
        return {"list": self._parse_list(page)[:24]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = max(1, int(pg)) if str(pg).isdigit() else 1
        path = "/vodtype/%s.html" % tid if pg == 1 else "/vodtype/%s-%d.html" % (tid, pg)
        page = self._fetch_page(self.host + path)
        lst = self._parse_list(page)
        pc = self._pagecount(page, "/vodtype/%s" % tid)
        return {"list": lst, "page": pg, "pagecount": pc, "limit": 72, "total": pc * 72}

    def detailContent(self, ids):
        result = []
        for vid in ids:
            vid = str(vid).strip()
            detail_url = "%s/%s.html" % (self.host, vid)
            page = self._fetch_page(detail_url)
            if not page:
                # 详情页抓不到也不能返回空: 给播放页地址兜底, 播放时再提取/嗅探
                result.append({
                    "vod_id": vid,
                    "vod_name": "风月阁" + vid,
                    "vod_pic": "",
                    "vod_remarks": "诊断:详情页抓取为空",
                    "vod_content": "诊断:详情页抓取为空",
                    "vod_play_from": "在线播放",
                    "vod_play_url": "第01集$%s/vodplay/%s/1/1.html" % (self.host, vid),
                })
                continue
            tm = re.search(r'<div class="song-info"[^>]*>\s*<h3>(.*?)</h3>', page, re.S)
            if tm:
                name = self._text(tm.group(1))
            else:
                pt = re.search(r"<title>(.*?)</title>", page, re.S)
                name = self._text(pt.group(1)).split("-")[0].strip() if pt else ""
            pm = re.search(r"background-image:\s*url\(['\"]?([^'\")]+)", page)
            pic = self._abs(pm.group(1)) if pm else ""
            cm = re.search(r"简介：(.*?)</p>", page, re.S)
            content = self._text(cm.group(1)) if cm else name
            # 详情只做本地解析: 有直链用直链, 没有给播放页地址, 播放时再提取/嗅探
            media = self._extract_media(page)
            play_id = media or "%s/vodplay/%s/1/1.html" % (self.host, vid)
            iframe_m = re.search(r'<iframe[^>]+src=["\']([^"\']+)', page, re.I)
            diag = "诊断:页%d字 直链%s iframe:%s" % (
                len(page), "有" if media else "无",
                (iframe_m.group(1)[:70] if iframe_m else "无"))
            result.append({
                "vod_id": vid,
                "vod_name": "[%s] %s" % (diag, name),
                "vod_pic": pic,
                "vod_remarks": diag,
                "vod_content": diag + " " + content,
                "vod_play_from": "在线播放",
                "vod_play_url": ("第01集[%s]$" % diag) + play_id,
            })
        return {"list": result}

    def searchContent(self, key, quick, pg="1"):
        pg = max(1, int(pg)) if str(pg).isdigit() else 1
        ew = urllib.parse.quote(str(key))
        path = "/s/index.html?wd=%s" % ew if pg == 1 else "/s/%s/page/%d.html" % (ew, pg)
        page = self._fetch_page(self.host + path)
        lst = self._parse_list(page)
        pc = self._pagecount(page, "/s/%s/page" % ew)
        return {"list": lst, "page": pg, "pagecount": pc, "limit": 72, "total": pc * 72}

    def playerContent(self, flag, id, vipFlags):
        url = self._abs(str(id).strip())
        if not self.isVideoFormat(url):
            # 播放页提取直链, 提取不到去详情页提取, 都没有交壳嗅探播放页
            media = self._extract_media(self._fetch(url))
            if not media:
                id_m = re.search(r"/vodplay/(\d+)/", url)
                if id_m:
                    media = self._extract_media(
                        self._fetch("%s/%s.html" % (self.host, id_m.group(1))))
            if media:
                url = media
        return {
            "parse": 0 if self.isVideoFormat(url) else 1,
            "jx": 0,
            "url": url,
            "header": {"User-Agent": self.ua, "Referer": self.host + "/"},
        }

    def localProxy(self, param):
        return [404, "text/plain", ""]

    def destroy(self):
        pass
