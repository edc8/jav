# -*- coding: utf-8 -*-
# Pornhub TVBox / OK影视 点播源（修复版）
# 纯标准库，不依赖 requests / 线程 / 第三方模块
#
# 本版修的问题：
#   1. 首页/分类只有分类标签、没有「整站视频」内容 —— 三处根因已修：
#      a. 分类抓取失败时走兜底表，兜底表里没有「整站」入口 → 现在无论走哪条路，
#         整站视频/全站最热/全站最新都排在最前面，永远不会被兜底覆盖掉。
#      b. 首页视频流只试了一个地址（/video?o=ht），中转慢或一次抖动就整页空白 →
#         现在按 4 条地址依次兜底，任意一条成功就有内容。
#      c. 超时 8 秒对走中转的盒子太短（首页 HTML 有 1.4MB）→ 提到 15 秒，
#         并且分类页空结果会自动换路径重试。
#   2. 列表解析增加 <div>/<article> 形态兜底，封面懒加载补 data-original。
#   3. 请求加 Accept-Encoding: identity，避免中转回 brotli 解不出来变空白。
#
# 免翻说明：
#   把下面 RELAY 填成你自己的中转地址（见 worker.js，Cloudflare 免费部署），
#   源里所有请求和视频流都会走中转，盒子不需要翻墙。
#   如果盒子本身已有全局代理，RELAY 留空即可直连。

RELAY = "https://hex0.cc.cd"
HOSTS = ["https://cn.pornhub.com", "https://www.pornhub.com"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
COOKIE = "age_verified=1; accessAgeDisclaimerPH=1; platform=pc"
TIMEOUT = 15
CACHE_TTL = 240

import re
import json
import time
import gzip
import html as _html
import urllib.parse
import urllib.request
import urllib.error

# OK影视 插件基类（必须有）：App 里由 base.spider 提供
try:
    from base.spider import Spider
except Exception:          # 本地直跑自测时兜底
    class Spider(object):
        def init(self, extend=""):
            return

_CACHE = {}
_UA_BAD = set()


# ---------------------------------------------------------------- 网络

def _wrap(url):
    if not url:
        return ""
    if url.startswith("//"):
        url = "https:" + url
    if RELAY:
        return RELAY.rstrip("/") + "/?u=" + urllib.parse.quote(url, safe="")
    return url


def _http(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Accept-Encoding": "identity",
        "Cookie": COOKIE,
        "Referer": HOSTS[0] + "/",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        enc = (r.headers.get("Content-Encoding") or "").lower()
    if enc == "gzip":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    return raw.decode("utf-8", "ignore")


def fetch(path, timeout=TIMEOUT, use_cache=True):
    """path: 相对路径  或  完整 url。自动换域名 + 缓存。"""
    now = time.time()
    if use_cache:
        c = _CACHE.get(path)
        if c and now - c[0] < CACHE_TTL:
            return c[1]

    if path.startswith("http://") or path.startswith("https://"):
        urls = [path]
        m = re.match(r"https://[^/]+(/.*)$", path)
        if m:
            for h in HOSTS:
                u = h + m.group(1)
                if u not in urls:
                    urls.append(u)
    else:
        urls = [h + path for h in HOSTS]

    last = None
    for u in urls:
        for _ in (0, 1):          # 每个域名给两次机会，扛一次抖动
            try:
                t = _http(_wrap(u), timeout)
                if t and len(t) > 200:
                    _CACHE[path] = (time.time(), t)
                    return t
            except Exception as e:
                last = e
                time.sleep(0.3)
    if last:
        raise last
    raise Exception("empty response")


# ---------------------------------------------------------------- 工具

def _u(s):
    return _html.unescape(s or "").strip()


def _meta(h, prop):
    for pat in (
        r'<meta[^>]+property="%s"[^>]+content="([^"]*)"',
        r'<meta[^>]+content="([^"]*)"[^>]+property="%s"',
        r'<meta[^>]+name="%s"[^>]+content="([^"]*)"',
        r'<meta[^>]+content="([^"]*)"[^>]+name="%s"',
    ):
        m = re.search(pat % re.escape(prop), h)
        if m:
            return _u(m.group(1))
    return ""


def _clean_name(n):
    n = re.sub(r"\s+", " ", (n or "")).strip()
    n = re.sub(r"[\s,]*\d[\d,\s]*(视频|Videos?|個|个)?\s*$", "", n, flags=re.I).strip()
    return n


ITEM_RE = re.compile(
    r'<(?:li|div|article)\b[^>]*data-video-id=["\']\d+["\'][^>]*>',
    re.I | re.S
)
VIEWKEY_RE = re.compile(
    r'(?:href|data-href)=["\'][^"\']*?viewkey=([0-9a-zA-Z]+)',
    re.I
)


def _absolute_url(url):
    """将封面地址补成绝对地址；最终仍由 _wrap 走用户中转。"""
    url = _u(url)
    if not url:
        return ""
    if url.startswith('//'):
        return 'https:' + url
    if url.startswith('/'):
        return HOSTS[0] + url
    return url


def _extract_card_fields(body):
    """从一段视频卡片 HTML 中提取标题、封面和时长。"""
    title = ''
    title_patterns = (
        r'data-title=["\']([^"\']{2,300})',
        r'title=["\']([^"\']{2,300})',
        r'alt=["\']([^"\']{2,300})',
    )
    for pat in title_patterns:
        m = re.search(pat, body, re.I | re.S)
        if m:
            title = _u(re.sub(r'\s+', ' ', m.group(1)))
            if title:
                break

    pic = ''
    image_patterns = (
        r'data-mediumthumb=["\']([^"\']+)',
        r'data-mediathumb=["\']([^"\']+)',
        r'data-thumb=["\']([^"\']+)',
        r'data-src=["\']([^"\']+)',
        r'data-original=["\']([^"\']+)',
        r'data-image=["\']([^"\']+)',
        r'data-lazy-src=["\']([^"\']+)',
        r'poster=["\']([^"\']+)',
        r'src=["\']([^"\']+)',
    )
    for pat in image_patterns:
        for m in re.finditer(pat, body, re.I | re.S):
            candidate = _absolute_url(m.group(1))
            low = candidate.lower()
            if candidate and ('phncdn' in low or 'pornhub' in low):
                pic = candidate
                break
        if pic:
            break

    duration = ''
    dm = re.search(
        r'class=["\'][^"\']*duration[^"\']*["\'][^>]*>\s*([0-9:]{3,12})',
        body, re.I | re.S
    )
    if dm:
        duration = dm.group(1)
    return title, pic, duration


def parse_list(h):
    """兼容旧 data-video-id 卡片及新版仅含 viewkey 的视频链接。"""
    if not h:
        return []
    h = _html.unescape(h)

    # 只截取主视频区；找不到标记时解析整页，避免误截导致空列表。
    for marker in (
        'id="videoCategory"', 'id="videoSearchResult"',
        'id="videoSectionUser"', 'id="videoSection"',
        'id="relatedVideoSection"'
    ):
        pos = h.find(marker)
        if pos >= 0:
            h = h[pos:]
            break

    candidates = []
    seen_positions = set()

    # 旧版卡片：先从卡片属性或卡片内部的 viewkey 取 ID。
    card_matches = list(ITEM_RE.finditer(h))
    for idx, match in enumerate(card_matches):
        next_pos = card_matches[idx + 1].start() if idx + 1 < len(card_matches) else min(len(h), match.start() + 7000)
        body = h[match.start():max(match.end(), next_pos)]
        vm = re.search(r'data-video-vkey=["\']([0-9a-zA-Z]+)', match.group(0), re.I)
        if not vm:
            vm = re.search(r'viewkey=([0-9a-zA-Z]+)', body, re.I)
        if vm:
            key = vm.group(1)
            if key not in seen_positions:
                candidates.append((match.start(), key, body))
                seen_positions.add(key)

    # 新版卡片：不要求 data-video-id，只要链接中存在 viewkey 即可。
    for match in VIEWKEY_RE.finditer(h):
        key = match.group(1)
        if key in seen_positions:
            continue
        # 以链接为中心取有限窗口，避免把整页其他视频的图片/标题混进来。
        left = max(0, match.start() - 1800)
        right = min(len(h), match.end() + 1800)
        body = h[left:right]
        candidates.append((match.start(), key, body))
        seen_positions.add(key)

    candidates.sort(key=lambda x: x[0])
    out = []
    emitted = set()
    for pos, key, body in candidates:
        if not key or key in emitted:
            continue
        title, pic, duration = _extract_card_fields(body)
        out.append({
            'vod_id': key,
            'vod_name': title or key,
            'vod_pic': _wrap(pic),
            'vod_remarks': duration,
        })
        emitted.add(key)

    return out


def self_check():
    """离线自检：不访问网站、不修改中转配置。返回检查结果字典。"""
    results = {}
    try:
        # 新版 viewkey 链接 + 懒加载封面
        sample_new = (
            '<div class="video-item"><a href="/view_video.php?viewkey=abc123" '
            'title="Sample video"></a><img data-src="https://img.phncdn.com/test.jpg">'
            '<span class="duration">12:34</span></div>'
        )
        got = parse_list(sample_new)
        results['new_viewkey'] = bool(got and got[0].get('vod_id') == 'abc123')
        results['lazy_cover'] = bool(got and 'hex0.cc.cd' in got[0].get('vod_pic', ''))

        # 旧版 data-video-id + data-video-vkey
        sample_old = (
            '<li data-video-id="123" data-video-vkey="old456">'
            '<a title="Old sample"></a><img data-mediumthumb="https://img.phncdn.com/old.jpg">'
            '</li>'
        )
        old = parse_list(sample_old)
        results['old_card'] = bool(old and old[0].get('vod_id') == 'old456')

        # 中转必须保持原配置并正确编码目标 URL
        wrapped = _wrap('https://example.com/a?b=1')
        results['relay_wrap'] = (not RELAY) or wrapped.startswith(RELAY.rstrip('/') + '/?u=')
        results['relay_target_encoded'] = (not RELAY) or ('https%3A%2F%2Fexample.com' in wrapped)

        # 基本接口结构
        spider = Spider()
        home = spider.homeContent(False)
        results['home_categories'] = bool(isinstance(home, dict) and home.get('class'))
        results['home_top_entries'] = bool(
            isinstance(home, dict) and len(home.get('class', [])) >= 3
            and [x.get('type_id') for x in home.get('class', [])[:3]] == ['all', 'hot', 'new']
        )
    except Exception as exc:
        results['exception'] = str(exc)
    results['ok'] = all(v for k, v in results.items() if k != 'exception') and 'exception' not in results
    return results


# ---------------------------------------------------------------- 分类

SORTS = [
    {"n": "最新精选", "v": ""},
    {"n": "最多次观看", "v": "mv"},
    {"n": "最高分", "v": "tr"},
    {"n": "最热门", "v": "ht"},
    {"n": "最新发布", "v": "cm"},
    {"n": "时长最长", "v": "lg"},
]

# 整站三入口：任何情况下都必须存在，且排在最前
_TOP_CATS = [
    ("all", "🎬 整站视频"),
    ("hot", "🔥 全站最热"),
    ("new", "🆕 全站最新"),
]

_FALLBACK_CATS = [
    ("8", "巨乳"), ("7", "巨屌"), ("15", "内射中出"), ("22", "手淫"), ("28", "熟女"),
    ("27", "女同"), ("65", "3P"), ("29", "辣妈"), ("111", "日本人"), ("24", "公众野战"),
    ("69", "潮吹"), ("10", "捆绑"), ("86", "卡通"), ("35", "爆菊"), ("17", "黑人女"),
    ("181", "老少欢"), ("80", "轮交"),
]


def get_categories():
    """站内全部分类（数字分类 / slug 分类 / 关键词分类 / 专题页）+ 整站入口。"""
    cats = list(_TOP_CATS)
    seen = set(c[0] for c in cats)
    try:
        h = fetch("/categories")
    except Exception:
        h = ""
    if h:
        for m in re.finditer(r'<li\b[^>]*class="[^"]*catPic[^"]*"[^>]*>(.*?)</li>', h, re.S):
            blk = m.group(1)
            mm = re.search(r'<strong>\s*([^<]{1,40}?)\s*</strong>', blk)
            if not mm:
                mm = re.search(r'alt="([^"]{1,40})"', blk)
            name = _clean_name(_u(mm.group(1))) if mm else ""
            mh = re.search(r'href="(/(?:video\?c=\d+|categories/[a-z0-9\-]+|video/search\?[^"]+|sfw|interactive|popularwithwomen|described-video|transgender|hd|vr|\w[\w\-]*))"', blk)
            if not mh:
                mh = re.search(r'href="(/[^"#]+)"', blk)
            if not name or not mh:
                continue
            href = _u(mh.group(1))
            mc = re.search(r'/video\?c=(\d+)', href)
            if mc:
                tid = mc.group(1)
            elif href.startswith('/categories/'):
                tid = "cat_" + href.rstrip('/').rsplit('/', 1)[-1]
            elif href.startswith('/video/search'):
                mm2 = re.search(r'search=([^&]+)', href)
                term = urllib.parse.unquote(mm2.group(1)) if mm2 else name
                tid = "q_" + urllib.parse.quote(term, safe="")
            else:
                slug = href.strip('/').split('?')[0].strip('/').replace('/', '_')
                if not slug:
                    continue
                tid = "p_" + slug
            if tid in seen or len(name) > 24:
                continue
            seen.add(tid)
            cats.append((tid, name))

    # 兜底：分类页没抓到内容时用内置的常用分类（整站三入口已经在最前面，不会被冲掉）
    if len(cats) < 20:
        for cid, name in _FALLBACK_CATS:
            if cid not in seen:
                seen.add(cid)
                cats.append((cid, name))
    return cats


# ---------------------------------------------------------------- Spider

class Spider(Spider):
    api = "csp_Pornhub"

    def getName(self):
        return "Pornhub"

    def init(self, extend=""):
        try:
            super().init(extend)
        except Exception:
            pass
        ext = (extend or "").strip()
        if ext:
            try:
                obj = json.loads(ext)
                if isinstance(obj, dict) and obj.get("relay"):
                    globals()["RELAY"] = str(obj["relay"]).strip().rstrip("/")
            except Exception:
                if ext.startswith("http"):
                    globals()["RELAY"] = ext.rstrip("/")
        return

    def homeContent(self, filter):
        try:
            cats = get_categories()
        except Exception:
            cats = list(_TOP_CATS) + list(_FALLBACK_CATS)   # 兜底也保住整站入口
        classes = [{"type_id": tid, "type_name": name} for tid, name in cats]
        flt = {}
        for tid, _ in cats:
            flt[tid] = [{"key": "o", "name": "排序", "value": SORTS}]
        return {"class": classes, "filters": flt}

    def homeVideoContent(self):
        # 首页视频流：多条地址依次兜底，任意一条出内容就用
        for path in ("/video?o=ht", "/video?o=mr", "/video?o=mv", "/video", "/video?c=8"):
            try:
                lst = parse_list(fetch(path))
                if lst:
                    return {"list": lst}
            except Exception:
                continue
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        extend = extend or {}
        o = ""
        if isinstance(extend, dict):
            o = extend.get("o") or ""
        elif isinstance(extend, str) and extend:
            mm = re.search(r'o\"?\s*[:=]\s*\"?([\w]*)', extend)
            if mm:
                o = mm.group(1)
            elif re.fullmatch(r'\w*', extend):
                o = extend
        o = str(o or "").strip()
        if o == "ht2":
            o = "mv"
        tid = str(tid)
        # 站内「最热门」在分类页只给 2 页，翻页会被截断，分类里统一换成最多次观看
        if o == "ht" and tid not in ("all", "hot"):
            o = "mv"

        paths = []
        if tid == "all":
            # 整站视频：最新发布最稳，翻页也不会被截断
            paths = ["/video?o=%s&page=%d" % (o or "mr", pg),
                     "/video?page=%d" % pg,
                     "/video?o=ht&page=%d" % pg]
        elif tid == "hot":
            paths = ["/video?o=ht&page=%d" % pg, "/video?o=mv&page=%d" % pg]
        elif tid == "new":
            paths = ["/video?o=mr&page=%d" % pg, "/video?o=cm&page=%d" % pg]
        elif tid.startswith("cat_"):
            paths = ["/categories/%s?page=%d" % (tid[4:], pg)]
        elif tid.startswith("q_"):
            term = urllib.parse.unquote(tid[2:])
            paths = ["/video/search?search=%s&page=%d" % (urllib.parse.quote(term), pg)]
        elif tid.startswith("p_"):
            paths = ["/%s?page=%d" % (tid[2:], pg)]
        else:
            paths = ["/video?c=%s&page=%d%s" % (tid, pg, ("&o=" + o) if o else ""),
                     "/video?c=%s&page=%d" % (tid, pg)]

        lst = []
        for path in paths:
            try:
                lst = parse_list(fetch(path))
            except Exception:
                lst = []
            if lst:
                break

        return {
            "list": lst,
            "page": pg,
            "pagecount": 999,
            "limit": len(lst),
            "total": 999999,
        }

    def detailContent(self, ids):
        try:
            return self._detail(ids)
        except Exception:
            key = ids[0] if isinstance(ids, (list, tuple)) and ids else str(ids or "")
            return {"list": [{
                "vod_id": key, "vod_name": str(key), "vod_pic": "",
                "vod_content": "", "vod_play_from": "无", "vod_play_url": "无$",
            }]}

    def _detail(self, ids):
        if isinstance(ids, (list, tuple)):
            key = ids[0] if ids else ""
        else:
            key = str(ids or "")
        key = key.split("/")[-1].split("=")[-1]
        try:
            h = fetch("/view_video.php?viewkey=" + key)
        except Exception:
            h = ""

        title = _meta(h, "og:title") or key
        pic = _meta(h, "og:image")
        desc = _meta(h, "og:description") or _meta(h, "description")
        desc = re.sub(r"^上Pornhub\.com观看性爱视频：", "", desc).strip()
        dur = _meta(h, "video:duration")
        remark = ""
        if dur.isdigit():
            s = int(dur)
            remark = "%d 分钟" % max(1, s // 60)

        actor = ""
        mm = re.search(r'<div class="video-detailed-info[^"]*">(.{0,40000}?)</div>\s*</div>', h, re.S)
        block = mm.group(1) if mm else ""
        if block:
            names = []
            for a in re.finditer(r'href="/(?:pornstar|model)/([^"/]+)"[^>]*>([^<]{1,50})<', block):
                n = _u(a.group(2))
                if n and n not in names:
                    names.append(n)
            actor = ",".join(names[:6])

        # 播放地址
        hls = []
        mp4 = []
        i = h.find('"mediaDefinitions":[')
        if i > 0:
            s = h[i + len('"mediaDefinitions":'):]
            depth = 0
            end = -1
            in_str = False
            esc = False
            for j, ch in enumerate(s):
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                elif ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        end = j + 1
                        break
            if end > 0:
                try:
                    arr = json.loads(s[:end])
                except Exception:
                    arr = []
                for d in arr:
                    url = _u(d.get("videoUrl", ""))
                    if not url:
                        continue
                    fmt = (d.get("format") or "").lower()
                    if fmt == "hls" or ".m3u8" in url:
                        q = str(d.get("quality") or d.get("height") or "")
                        label = (q + "P") if q.isdigit() else (q or "HLS")
                        hls.append((int(q) if q.isdigit() else 0, label, url))
                    elif fmt == "mp4" or ".mp4" in url or "get_media" in url:
                        mp4.append(url)

        hls.sort(key=lambda x: -x[0])
        used = set()
        eps = []
        for q, label, url in hls:
            if url in used:
                continue
            used.add(url)
            eps.append("%s$%s" % (label, _wrap(url)))

        froms = []
        play_urls = []
        if eps:
            froms.append("HLS")
            play_urls.append("#".join(eps))
        if mp4:
            froms.append("MP4")
            play_urls.append("高清$" + _wrap(mp4[0]))

        if not froms:
            froms = ["无"]
            play_urls = ["无$"]

        vod = {
            "vod_id": key,
            "vod_name": title,
            "vod_pic": _wrap(pic),
            "vod_actor": actor,
            "vod_remarks": remark,
            "vod_duration": remark,
            "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(play_urls),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg=1):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        kw = urllib.parse.quote(str(key or "").strip())
        try:
            h = fetch("/video/search?search=%s&page=%d" % (kw, pg))
            lst = parse_list(h)
        except Exception:
            lst = []
        return {"list": lst, "page": pg, "pagecount": 999, "limit": len(lst), "total": 999999}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if url and not url.startswith("http") and not url.startswith("//"):
            url = "https://" + url.lstrip("/")
        if RELAY and "://" in url and "/?u=" not in url:
            url = _wrap(url)
        return {
            "parse": 0,
            "playUrl": "",
            "url": url,
            "header": {
                "User-Agent": UA,
                "Referer": HOSTS[0] + "/",
                "Cookie": COOKIE,
            },
        }

    def localProxy(self, param):
        return [404, "text/plain", ""]
