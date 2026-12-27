# -*- coding: utf-8 -*-
"""
91porn -> FongMi / TVBox Python spider (type 3)

说明:
- 只抓取游客/你自己登录会话下网页本来就返回的内容,不绕过登录、VIP、
  每日观看上限或人机验证。站点返回验证页或要求登录时,列表/播放会为空
  或回退到网页嗅探,需要你在浏览器里完成验证/登录后再试。
- ext 可选,两种写法:
    "https://www.91porn.com"                         # 换镜像域名
    {"host": "https://www.91porn.com", "cookie": ""} # cookie 填你自己
                                                      # 浏览器登录后的 Cookie
- 解析逻辑参考公开的页面结构:分类 /v.php?category=xx&viewtype=basic&page=N,
  详情 /view_video.php?viewkey=xxxx,播放地址在详情页 strencode2(...) 里
  百分号编码,解码后是 m3u8/mp4 直链。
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
except Exception:  # 本地调试时没有 base.spider 也能导入解析函数
    class _BaseSpider(object):
        pass


CATEGORIES = [
    ("mr", "最新发布"),
    ("hot", "当前最热"),
    ("rf", "加精推荐"),
    ("top", "本月最热"),
    ("mf", "最多收藏"),
    ("md", "最多讨论"),
    ("hd", "高清视频"),
    ("ori", "原创视频"),
]

ANCHOR_RE = re.compile(
    r"""<a\b[^>]*?href=["']([^"']*view_video(?:_hd)?\.php\?[^"']*viewkey=[^"']*)["'][^>]*>(.*?)</a>""",
    re.I | re.S,
)
STREAM_RE = re.compile(
    r"""https?://[^\s"'<>\\]+?\.(?:m3u8|mp4)(?:\?[^\s"'<>\\]*)?""", re.I
)
ENCODED_RE = re.compile(r"""strencode2\(\s*["']([^"']+)["']""", re.I)


def _strip_tags(fragment):
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _attr(fragment, name):
    m = re.search(name + r"""\s*=\s*["']([^"']*)["']""", fragment or "", re.I)
    return html.unescape(m.group(1)) if m else ""


def encode_vod_id(viewkey, title="", pic=""):
    """把标题/封面编进 vod_id,详情页就不用再请求一次站点。

    详情页请求可能消耗每日观看额度,能省一次是一次。
    """
    raw = json.dumps(
        {"k": viewkey, "t": title, "p": pic}, ensure_ascii=False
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
    if vod_id.startswith("http"):
        return (parse_qs(urlparse(vod_id).query).get("viewkey") or [""])[0], "", ""
    return vod_id, "", ""


def parse_listing(page_html, page_url):
    """列表页 HTML -> vod 卡片列表。"""
    candidates = []
    for href, inner in ANCHOR_RE.findall(page_html or ""):
        url = urljoin(page_url, html.unescape(href))
        query = parse_qs(urlparse(url).query)
        viewkey = (query.get("viewkey") or [""])[0]
        if not viewkey:
            continue
        img = re.search(r"<img\b[^>]*>", inner, re.I)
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
        if not pic:
            bg = re.search(r"background(?:-image)?\s*:[^;]*url\(([^)]+)\)", inner, re.I)
            pic = bg.group(1).strip("\"' ") if bg else ""
        # 占位图/懒加载的空白图不算封面
        if pic.startswith("data:") or "placeholder" in pic or "blank" in pic:
            pic = ""
        title_node = re.search(
            r"""class=["'][^"']*video-title[^"']*["'][^>]*>(.*?)</""", inner, re.I | re.S
        )
        duration_node = re.search(
            r"""class=["'][^"']*duration[^"']*["'][^>]*>(.*?)</""", inner, re.I | re.S
        )
        title = (
            _strip_tags(title_node.group(1)) if title_node else ""
        ) or _attr(img_tag, "alt") or _strip_tags(inner)
        candidates.append(
            {
                "vod_id": viewkey,
                "vod_name": title or viewkey,
                "vod_pic": urljoin(page_url, pic) if pic else "",
                "vod_remarks": _strip_tags(duration_node.group(1)) if duration_node else "",
                "_token": (query.get("c") or [""])[0],
            }
        )
    # 站点会混入隐藏卡片:其 c 参数是当前页 token 前面加了 "a",标题/封面
    # 可能是别人的,需要过滤掉。
    tokens = {c["_token"] for c in candidates}
    videos, seen = [], set()
    for item in candidates:
        token = item.pop("_token")
        if token.startswith("a") and token[1:] in tokens:
            continue
        if item["vod_id"] in seen:
            continue
        seen.add(item["vod_id"])
        item["vod_id"] = encode_vod_id(
            item["vod_id"], item["vod_name"], item["vod_pic"]
        )
        videos.append(item)
    return videos


def parse_stream(page_html, page_url):
    """详情页 HTML -> m3u8/mp4 直链,找不到返回空串。"""
    # 真实地址优先:百分号编码在 strencode2("...") 里。
    # 页面里第一个普通 <source> 可能是占位视频,不能先用它。
    for encoded in ENCODED_RE.findall(page_html or ""):
        decoded = unquote(html.unescape(encoded))
        m = STREAM_RE.search(decoded.replace("\\/", "/"))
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


def parse_detail_meta(page_html, page_url):
    title = ""
    for pattern in (
        r"""<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)["']""",
        r"""<h1[^>]*>(.*?)</h1>""",
        r"""<title[^>]*>(.*?)</title>""",
    ):
        m = re.search(pattern, page_html or "", re.I | re.S)
        if m and _strip_tags(m.group(1)):
            title = _strip_tags(m.group(1))
            break
    title = re.sub(r"\s*[-|].*91porn.*$", "", title, flags=re.I).strip()
    pic = ""
    m = re.search(
        r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)["']""",
        page_html or "",
        re.I,
    )
    if m:
        pic = urljoin(page_url, html.unescape(m.group(1)))
    return title, pic


class Spider(_BaseSpider):
    def __init__(self):
        self.host = "https://91porn.com"
        self.cookie = ""
        self._opener = None
        self._warmed = False
        self._detail_cache = {}  # viewkey -> (timestamp, html),省额度也省时间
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

    # ---- 基础 ----
    def getName(self):
        return "91porn"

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

    # ---- 网络:兼容新版 FongMi self.net、经典 self.fetch、纯标准库 ----
    def _get(self, url):
        errors = []
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                resp = net.req(
                    url,
                    {"headers": self.header, "timeout": 15000, "cookie": True},
                )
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
        """先访问首页建立站点会话 Cookie,再请求列表页。"""
        if self._warmed:
            return
        self._warmed = True
        try:
            self._get("{}/index.php?_vkb={}".format(self.host, int(time.time() * 1000)))
        except Exception:
            pass

    @staticmethod
    def _diagnose(page_html, exc=None):
        """列表为空时给出可读原因,方便定位是网络、验证还是解析问题。"""
        if exc is not None:
            return "网络请求失败:{}。请确认电视/FongMi所在网络能打开站点首页".format(exc)
        text = page_html or ""
        if not text.strip():
            return "站点返回空页面,可能是网络不通或被拦截"
        lowered = text.lower()
        if any(
            marker in lowered
            for marker in ("cf-chl-", "challenge-platform", "人机验证", "verify you are human", "滑块验证")
        ):
            return "站点返回了人机验证页,需要先在浏览器完成验证并填入Cookie"
        if "viewkey=" in lowered:
            return "页面里有视频链接但解析出0条,请把这一行提示发回来修解析"
        title_match = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        title = _strip_tags(title_match.group(1)) if title_match else ""
        return "站点返回的不是列表页(页面标题:{})。可能需要登录、换镜像域名,或当前网络打不开站点".format(
            title or "无"
        )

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
        # 用一条诊断卡片代替空白页,用户能直接看到卡在哪一步。
        result = self._page_result(
            [
                {
                    "vod_id": encode_vod_id("", "列表为空", ""),
                    "vod_name": "⚠ 列表为空",
                    "vod_pic": "",
                    "vod_remarks": reason,
                }
            ],
            pg,
        )
        result["msg"] = reason
        result["pagecount"] = int(pg or 1)
        return result

    def _detail_url(self, vod_id):
        vod_id = str(vod_id or "")
        if vod_id.startswith("http"):
            return vod_id
        viewkey, _, _ = decode_vod_id(vod_id)
        return "{}/view_video.php?viewkey={}".format(self.host, quote(viewkey))

    def _detail_html(self, viewkey):
        cached = self._detail_cache.get(viewkey)
        if cached and time.time() - cached[0] < 600:
            return cached[1]
        page_html = self._get(self._detail_url(viewkey))
        self._detail_cache[viewkey] = (time.time(), page_html)
        return page_html

    def _page_result(self, videos, pg):
        pg = int(pg or 1)
        return {
            "list": videos,
            "page": pg,
            # 站点不给总页数;有内容就假定还有下一页,空页时 FongMi 会停。
            "pagecount": pg + 1 if videos else pg,
            "limit": len(videos) or 20,
            "total": 9999 if videos else 0,
        }

    # ---- TVBox 入口 ----
    def homeContent(self, filter):
        return {
            "class": [
                {"type_id": tid, "type_name": name} for tid, name in CATEGORIES
            ]
        }

    def homeVideoContent(self):
        return {"list": self.categoryContent("mr", "1", False, {})["list"]}

    def categoryContent(self, tid, pg, filter, extend):
        url = "{}/v.php?category={}&viewtype=basic&page={}&_vkb={}".format(
            self.host, quote(str(tid)), int(pg or 1), int(time.time() * 1000)
        )
        return self._listing(url, pg)

    def detailContent(self, ids):
        result = []
        for vod_id in ids or []:
            viewkey, title, pic = decode_vod_id(vod_id)
            if not title:
                # 只有裸 viewkey(比如从历史记录进来)才需要请求详情页;
                # 从列表进来的标题/封面已经编在 vod_id 里,不浪费额度。
                url = self._detail_url(viewkey)
                try:
                    title, pic = parse_detail_meta(self._detail_html(viewkey), url)
                except Exception:
                    pass
                title = title or viewkey
            result.append(
                {
                    "vod_id": vod_id,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_play_from": "91porn",
                    "vod_play_url": "播放${}".format(viewkey),
                }
            )
        return {"list": result}

    def searchContent(self, key, quick, pg="1"):
        url = (
            "{}/search_result.php?search_id={}&search_type=search_videos&page={}"
            .format(self.host, quote(str(key)), int(pg or 1))
        )
        return self._listing(url, pg)

    def playerContent(self, flag, id, vipFlags):
        viewkey, _, _ = decode_vod_id(id)
        url = self._detail_url(viewkey)
        try:
            stream = parse_stream(self._detail_html(viewkey), url)
        except Exception:
            stream = ""
        if stream:
            return {"parse": 0, "url": stream, "header": self.header}
        # 没解析到直链(可能要登录/验证/已达上限):交给 FongMi 网页嗅探兜底。
        return {
            "parse": 1,
            "url": url,
            "header": self.header,
            "msg": "未解析到播放地址,可能需要登录、过验证,或已达每日观看上限",
        }
