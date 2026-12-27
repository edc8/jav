# -*- coding: utf-8 -*-
"""
91Porn 播放源 (蜂蜜 / FongMi Python 规范, type 3)

按 tvbox_source_writer 技能包的模板编写:
- 只用标准库,盒子环境不一定有 bs4/lxml
- 网络三路兜底:self.net.req -> self.fetch -> urllib
- 标题封面编进 vod_id,详情不重复请求站点,省游客额度
- 详情页缓存 10 分钟,重复播放不重复请求
- 列表为空返回诊断卡片,不让用户对着空白页猜
- ext 可传 {"host": "镜像域名", "cookie": "用户自己的登录Cookie"}
- 不绕过登录、VIP、每日上限和人机验证
"""
import base64
import html
import json
import re
import sys
import time
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse

sys.path.append("..")
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


# 站点分类 (v.php?category= 标识, 名称)
CATEGORIES = [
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

STREAM_RE = re.compile(
    r"""https?://[^\s"'<>\\]+?\.(?:m3u8|mp4)(?:\?[^\s"'<>\\]*)?""", re.I
)


def _strip_tags(fragment):
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _attr(fragment, name):
    m = re.search(name + r"""\s*=\s*["']([^"']*)["']""", fragment or "", re.I)
    return html.unescape(m.group(1)) if m else ""


def encode_vod_id(vod_key, title="", pic=""):
    raw = json.dumps(
        {"k": vod_key, "t": title, "p": pic}, ensure_ascii=False
    ).encode("utf-8")
    return "vk_" + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_vod_id(vod_id):
    vod_id = str(vod_id or "")
    if vod_id.startswith("vk_"):
        try:
            raw = vod_id[3:]
            raw += "=" * (-len(raw) % 4)
            data = json.loads(base64.urlsafe_b64decode(raw).decode("utf-8"))
            return data.get("k", ""), data.get("t", ""), data.get("p", "")
        except Exception:
            return "", "", ""
    return vod_id, "", ""


def parse_listing(page_html, page_url):
    """列表页 HTML -> vod 卡片列表。详情链接特征:view_video.php?viewkey="""
    anchor_re = re.compile(
        r"""<a\b[^>]*?href=["']([^"']*view_video\.php\?[^"']*?viewkey=([A-Za-z0-9]+)[^"']*)["'][^>]*>""",
        re.I,
    )
    matches = list(anchor_re.finditer(page_html or ""))
    videos, seen = [], set()
    for i, match in enumerate(matches):
        vod_key = match.group(2)
        if vod_key in seen:
            continue
        seen.add(vod_key)
        # 标题、封面、时长可能在锚点外,取到下一条详情链接前的片段一起找
        end = matches[i + 1].start() if i + 1 < len(matches) else match.start() + 3000
        chunk = page_html[match.start():min(end, match.start() + 3000)]

        img = re.search(r"<img\b[^>]*>", chunk, re.I)
        img_tag = img.group(0) if img else ""
        pic = (
            _attr(img_tag, "data-src")
            or _attr(img_tag, "data-original")
            or _attr(img_tag, "data-lazy-src")
            or _attr(img_tag, "src")
        )
        if not pic:
            srcset = _attr(img_tag, "srcset")
            pic = srcset.split(",")[0].strip().split(" ")[0] if srcset else ""
        if pic.startswith("data:") or "placeholder" in pic:
            pic = ""
        pic = urljoin(page_url, pic) if pic else ""

        title = ""
        m = re.search(
            r"""class=["'][^"']*video-title[^"']*["'][^>]*>(.*?)</""",
            chunk, re.I | re.S,
        )
        if m:
            title = _strip_tags(m.group(1))
        title = title or _attr(img_tag, "alt") or _attr(match.group(0), "title") or vod_key

        remarks = ""
        m = re.search(
            r"""class=["'][^"']*duration[^"']*["'][^>]*>(.*?)</""",
            chunk, re.I | re.S,
        )
        if m:
            remarks = _strip_tags(m.group(1))

        videos.append(
            {
                "vod_id": encode_vod_id(vod_key, title, pic),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            }
        )
    return videos


def parse_stream(page_html, page_url):
    """详情页 HTML -> 播放直链。"""
    # 直链百分号编码在 strencode2("...") 里,先解码再找。
    # 双引号串内含单引号的 src='...',两种引号要分开捕获。
    encoded_list = re.findall(r'''strencode2\(\s*"([^"]+)"''', page_html or "", re.I)
    encoded_list += re.findall(r"""strencode2\(\s*'([^']+)'""", page_html or "", re.I)
    for encoded in encoded_list:
        m = STREAM_RE.search(unquote(html.unescape(encoded)).replace("\\/", "/"))
        if m:
            return urljoin(page_url, html.unescape(m.group(0)))
    for pattern in (
        r"""(?:file|src|video_url|videoUrl)\s*[:=]\s*["']([^"']+?\.(?:m3u8|mp4)(?:\?[^"']*)?)["']""",
        r"""<source\b[^>]*src=["']([^"']+)["']""",
        r"""<video\b[^>]*src=["']([^"']+)["']""",
    ):
        m = re.search(pattern, page_html or "", re.I)
        if m:
            return urljoin(page_url, html.unescape(m.group(1)).replace("\\/", "/"))
    m = STREAM_RE.search((page_html or "").replace("\\/", "/"))
    return urljoin(page_url, html.unescape(m.group(0))) if m else ""


class Spider(_BaseSpider):
    def __init__(self):
        self.host = "https://www.91porn.co"
        self.cookie = ""
        self._opener = None
        self._warmed = False
        self._detail_cache = {}
        self.header = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Cache-Control": "no-cache",
            "Referer": self.host + "/",
        }

    def getName(self):
        return "91Porn"

    def init(self, extend=""):
        if extend:
            try:
                cfg = json.loads(extend) if isinstance(extend, str) else extend
            except Exception:
                cfg = extend
            if isinstance(cfg, dict):
                if cfg.get("host"):
                    self.host = str(cfg["host"]).rstrip("/")
                if cfg.get("cookie"):
                    self.cookie = str(cfg["cookie"])
            elif isinstance(cfg, str) and cfg.startswith("http"):
                self.host = cfg.rstrip("/")
            self.header["Referer"] = self.host + "/"
        if self.cookie:
            self.header["Cookie"] = self.cookie

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4)(\?|$)", url or "", re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        return [404, "text/plain", ""]

    # ---- 网络三路兜底 ----
    def _get(self, url):
        errors = []
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                resp = net.req(url, {"headers": self.header, "timeout": 15000, "cookie": True})
                content = (
                    resp.get("content") or ""
                    if isinstance(resp, dict)
                    else getattr(resp, "content", "") or getattr(resp, "text", "")
                )
                if content:
                    return content
                errors.append("net返回空内容")
            except Exception as exc:
                errors.append("net:{}".format(type(exc).__name__))
        fetch = getattr(self, "fetch", None)
        if callable(fetch):
            try:
                content = fetch(url, headers=self.header).text
                if content:
                    return content
                errors.append("fetch返回空内容")
            except Exception as exc:
                errors.append("fetch:{}".format(type(exc).__name__))
        try:
            import http.cookiejar
            import urllib.request

            if self._opener is None:
                self._opener = urllib.request.build_opener(
                    urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
                )
            req = urllib.request.Request(url, headers=self.header)
            with self._opener.open(req, timeout=20) as resp:
                charset = resp.headers.get_content_charset() or "utf-8"
                return resp.read().decode(charset, "ignore")
        except Exception as exc:
            errors.append("urllib:{}".format(type(exc).__name__))
            raise RuntimeError("请求失败({})".format(", ".join(errors)))

    def _warmup(self):
        if self._warmed:
            return
        self._warmed = True
        try:
            self._get(self.host + "/")
        except Exception:
            pass

    @staticmethod
    def _diagnose(page_html, exc=None):
        if exc is not None:
            return "网络请求失败:{}。请确认电视所在网络能打开站点首页".format(exc)
        text = page_html or ""
        if not text.strip():
            return "站点返回空页面,可能是网络不通或被拦截"
        lowered = text.lower()
        if any(m in lowered for m in ("cf-chl-", "challenge-platform", "人机验证", "verify you are human")):
            return "站点返回了人机验证页,需要先在浏览器完成验证并填入Cookie"
        title_match = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        title = _strip_tags(title_match.group(1)) if title_match else ""
        return "站点返回的不是列表页(页面标题:{})。可能需要登录、换镜像域名,或当前网络打不开站点".format(title or "无")

    def _page_result(self, videos, pg):
        pg = int(pg or 1)
        return {
            "list": videos,
            "page": pg,
            "pagecount": pg + 1 if videos else pg,
            "limit": len(videos) or 20,
            "total": 9999 if videos else 0,
        }

    def _listing(self, url, pg):
        self._warmup()
        try:
            page_html = self._get(url)
            videos = parse_listing(page_html, url)
            reason = "" if videos else self._diagnose(page_html)
        except Exception as exc:
            videos, reason = [], self._diagnose("", exc)
        if videos:
            return self._page_result(videos, pg)
        result = self._page_result(
            [{"vod_id": encode_vod_id("", "列表为空", ""), "vod_name": "⚠ 列表为空",
              "vod_pic": "", "vod_remarks": reason}],
            pg,
        )
        result["msg"] = reason
        result["pagecount"] = int(pg or 1)
        return result

    def _detail_url(self, vod_key):
        return "{}/view_video.php?viewkey={}".format(self.host, quote(str(vod_key)))

    def _detail_html(self, vod_key):
        cached = self._detail_cache.get(vod_key)
        if cached and time.time() - cached[0] < 600:
            return cached[1]
        page_html = self._get(self._detail_url(vod_key))
        self._detail_cache[vod_key] = (time.time(), page_html)
        return page_html

    # ---- TVBox 入口 ----
    def homeContent(self, filter):
        return {"class": [{"type_id": tid, "type_name": name} for tid, name in CATEGORIES]}

    def homeVideoContent(self):
        return {"list": self.categoryContent(CATEGORIES[0][0], "1", False, {})["list"]}

    def categoryContent(self, tid, pg, filter, extend):
        url = "{}/v.php?category={}&viewtype=basic&page={}".format(
            self.host, quote(str(tid)), int(pg or 1)
        )
        return self._listing(url, pg)

    def detailContent(self, ids):
        result = []
        for vod_id in ids or []:
            vod_key, title, pic = decode_vod_id(vod_id)
            result.append(
                {
                    "vod_id": vod_id,
                    "vod_name": title or vod_key,
                    "vod_pic": pic,
                    "vod_play_from": self.getName(),
                    "vod_play_url": "播放${}".format(vod_key),
                }
            )
        return {"list": result}

    def searchContent(self, key, quick, pg="1"):
        url = "{}/search_result.php?search_id={}&search_type=search_videos&page={}".format(
            self.host, quote(str(key)), int(pg or 1)
        )
        return self._listing(url, pg)

    def playerContent(self, flag, id, vipFlags):
        vod_key, _, _ = decode_vod_id(id)
        url = self._detail_url(vod_key)
        try:
            stream = parse_stream(self._detail_html(vod_key), url)
        except Exception:
            stream = ""
        if stream:
            return {"parse": 0, "url": stream, "header": self.header}
        return {
            "parse": 1,
            "url": url,
            "header": self.header,
            "msg": "未解析到播放地址,可能需要登录、过验证,或已达每日观看上限",
        }
