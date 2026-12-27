# -*- coding: utf-8 -*-
# TVBox / OK影视 Python 播放源: 91Porn
# 用法见对话中的 sites 配置片段; 换镜像域名时只改配置里的 ext, 不用改本文件。
# 说明: 本源只解析站点公开页面, 不绕过游客观看次数、登录或付费限制。

import html
import re
import sys
from urllib.parse import quote, unquote, urljoin

sys.path.append("..")
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def __init__(self):
        self.host = "https://www.91porn.co"
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 13; Pixel 7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Mobile Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.host + "/",
        }
        self.classes = [
            ("rf", "最近加精"),
            ("ori", "91原创"),
            ("hot", "当前最热"),
            ("top", "本月最热"),
            ("long", "10分钟以上"),
            ("longer", "20分钟以上"),
            ("tf", "本月收藏"),
            ("mf", "收藏最多"),
            ("hd", "高清"),
            ("md", "本月讨论"),
        ]

    def getName(self):
        return "91Porn"

    def init(self, extend=""):
        # ext 可填镜像域名, 例如 https://www.example.com
        if isinstance(extend, str) and extend.strip().startswith("http"):
            self.host = extend.strip().rstrip("/")
            self.headers["Referer"] = self.host + "/"

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4)(\?|$)", url or "", re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------- 基础请求 ----------
    def _get(self, url):
        try:
            resp = self.fetch(url, headers=self.headers, timeout=15)
        except TypeError:
            resp = self.fetch(url, headers=self.headers)
        if resp is None:
            return ""
        if isinstance(resp, str):
            return resp
        if isinstance(resp, bytes):
            return resp.decode("utf-8", "ignore")
        if isinstance(resp, dict):
            return resp.get("text") or resp.get("content") or ""
        text = getattr(resp, "text", "")
        if isinstance(text, bytes):
            return text.decode("utf-8", "ignore")
        return text or ""

    @staticmethod
    def _clean(text):
        text = re.sub(r"<[^>]+>", "", text or "")
        return html.unescape(text).strip()

    def _abs(self, url):
        return urljoin(self.host + "/", html.unescape(url or "").strip())

    # ---------- 列表解析 ----------
    def _parse_list(self, page_html):
        videos = []
        seen = set()
        pattern = re.compile(
            r"""href=["']([^"']*view_video\.php\?[^"']*?viewkey=([A-Za-z0-9]+)[^"']*)["']""",
            re.I,
        )
        matches = list(pattern.finditer(page_html or ""))
        for i, match in enumerate(matches):
            viewkey = match.group(2)
            if viewkey in seen:
                continue
            seen.add(viewkey)

            end = matches[i + 1].start() if i + 1 < len(matches) else match.start() + 3000
            chunk = page_html[match.start():min(end, match.start() + 3000)]

            title = ""
            m = re.search(
                r"""class=["'][^"']*video-title[^"']*["'][^>]*>(.*?)</""",
                chunk, re.I | re.S,
            )
            if m:
                title = self._clean(m.group(1))
            if not title:
                m = re.search(r"""title=["']([^"']+)["']""", chunk, re.I)
                title = self._clean(m.group(1)) if m else viewkey

            pic = ""
            m = re.search(r"""<img[^>]+(?:data-src|src)=["']([^"']+)["']""", chunk, re.I)
            if m:
                pic = self._abs(m.group(1))

            remarks = ""
            m = re.search(
                r"""class=["'][^"']*duration[^"']*["'][^>]*>(.*?)</""",
                chunk, re.I | re.S,
            )
            if m:
                remarks = self._clean(m.group(1))

            videos.append({
                "vod_id": "%s/view_video.php?viewkey=%s" % (self.host, viewkey),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return videos

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter):
        return {
            "class": [
                {"type_id": type_id, "type_name": type_name}
                for type_id, type_name in self.classes
            ],
            "filters": {},
        }

    def homeVideoContent(self):
        url = "%s/v.php?category=rf&viewtype=basic&page=1" % self.host
        return {"list": self._parse_list(self._get(url))}

    def categoryContent(self, tid, pg, filter, extend):
        url = "%s/v.php?category=%s&viewtype=basic&page=%s" % (
            self.host, quote(str(tid)), pg,
        )
        videos = self._parse_list(self._get(url))
        return {
            "list": videos,
            "page": int(pg),
            "pagecount": 999,
            "limit": len(videos),
            "total": 99999,
        }

    def detailContent(self, ids):
        detail_url = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        if not detail_url.startswith("http"):
            detail_url = self._abs(detail_url)
        page_html = self._get(detail_url)

        title = ""
        m = re.search(
            r"""<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)["']""",
            page_html, re.I,
        ) or re.search(r"<h4[^>]*>(.*?)</h4>", page_html, re.I | re.S) \
            or re.search(r"<title>(.*?)</title>", page_html, re.I | re.S)
        if m:
            title = self._clean(m.group(1))

        pic = ""
        m = re.search(
            r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)["']""",
            page_html, re.I,
        ) or re.search(r"""poster=["']([^"']+)["']""", page_html, re.I)
        if m:
            pic = self._abs(m.group(1))

        remarks = ""
        m = re.search(r"时长[:：]?\s*(?:</span>)?\s*(\d+:\d+(?::\d+)?)", page_html)
        if m:
            remarks = m.group(1)

        content = ""
        if "只可观看" in page_html and "strencode2" not in page_html:
            content = "站点提示游客观看次数可能已达上限, 请稍后再试或在站点登录后观看。"

        return {"list": [{
            "vod_id": detail_url,
            "vod_name": title or "91Porn",
            "vod_pic": pic,
            "vod_remarks": remarks,
            "vod_content": content,
            "vod_play_from": "91Porn",
            # 播放时再重新请求详情页提取直链, 避免直链过期
            "vod_play_url": "播放$%s" % detail_url,
        }]}

    def searchContent(self, key, quick, pg="1"):
        url = (
            "%s/search_result.php?search_id=%s"
            "&search_type=search_videos&page=%s"
        ) % (self.host, quote(str(key)), pg)
        videos = self._parse_list(self._get(url))
        return {
            "list": videos,
            "page": int(pg),
            "pagecount": 999,
            "limit": len(videos),
            "total": 99999,
        }

    # ---------- 播放解析 ----------
    def _extract_play_url(self, page_html):
        # 详情页播放器代码形如 document.write(strencode2("%3Csource%20src%3D'...'"))
        m = re.search(r'''strencode2\(\s*"([^"]+)"\s*\)''', page_html or "") \
            or re.search(r"""strencode2\(\s*'([^']+)'\s*\)""", page_html or "")
        if m:
            decoded = unquote(m.group(1))
            s = re.search(r"""src=["']([^"']+)["']""", decoded, re.I)
            if s:
                return html.unescape(s.group(1))

        m = re.search(
            r"""<(?:source|video)[^>]+src=["']([^"']+)["']""",
            page_html or "", re.I,
        )
        if m:
            return html.unescape(m.group(1))

        m = re.search(
            r"""https?://[^"'\s<>]+\.(?:m3u8|mp4)(?:\?[^"'\s<>]*)?""",
            page_html or "", re.I,
        )
        return html.unescape(m.group(0)) if m else ""

    def playerContent(self, flag, id, vipFlags):
        if self.isVideoFormat(id):
            return {
                "parse": 0,
                "playUrl": "",
                "url": id,
                "header": self.headers,
            }
        detail_url = id if str(id).startswith("http") else self._abs(str(id))
        play_url = self._extract_play_url(self._get(detail_url))
        if play_url:
            return {
                "parse": 0,
                "playUrl": "",
                "url": self._abs(play_url),
                "header": self.headers,
            }
        # 没提取到直链时交给 TVBox 嗅探详情页
        return {
            "parse": 1,
            "playUrl": "",
            "url": detail_url,
            "header": self.headers,
        }

    def localProxy(self, param):
        return [404, "text/plain", "", ""]
