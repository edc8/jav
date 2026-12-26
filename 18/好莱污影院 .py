# -*- coding: utf-8 -*-
# FongMi Python Spider — https://boutiquefire.xyz
# 按技能包 / FongMi 官方接口实现（base.spider.Spider + self.net + self.page）
# 列表：/index.php/ajax/data（verified JSON）
# 播放：play 页 player_aaaa encrypt=1 → unquote 得 m3u8（verified）
# 搜索：站点关闭（verified）

import json
import re
from urllib.parse import unquote, urljoin

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def init(self, extend=""):
        self.options = {}
        if isinstance(extend, str) and extend.strip():
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    self.options = parsed
            except Exception:
                self.options = {}

        self.host = str(self.options.get("host") or "https://boutiquefire.xyz").rstrip("/")
        self.limit = 10  # ajax 实测每页固定 10
        self.headers = {
            "User-Agent": self.net.getUserAgent(),
            "Referer": self.host + "/",
            "Accept": "application/json, text/html, */*;q=0.8",
            "X-Requested-With": "XMLHttpRequest",
        }

    def homeContent(self, filter):
        # verified：首页导航 type 20 / 21；另加「最新」用 ajax 全站列表
        return {
            "class": [
                {"type_id": "0", "type_name": "最新"},
                {"type_id": "20", "type_name": "国产视频"},
                {"type_id": "21", "type_name": "中文字幕"},
            ]
        }

    def homeVideoContent(self):
        return self.categoryContent("0", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend if isinstance(extend, dict) else {}
        pg = str(pg or "1")
        tid = str(tid or "0")

        items = []
        total = 0

        # 优先 JSON（技能包：self.net.json）
        data = self._ajax_list(tid, pg)
        if data:
            items = self._map_cards(data.get("list") or [])
            total = int(data.get("total") or 0)

        # 分类页 HTML 回退（ajax 对 tid 过滤不可靠时）
        if not items or (tid in ("20", "21") and not self._ajax_tid_ok(tid)):
            html_items, html_total = self._html_list(tid, pg)
            if html_items:
                items, total = html_items, html_total

        if total <= 0:
            total = len(items)
        return self.page(items, pg, self.limit, total)

    def searchContent(self, key, quick, pg="1"):
        # verified：搜索返回系统提示；suggest code=999 功能关闭
        return self.page([], pg, self.limit, 0)

    def detailContent(self, ids):
        # 按输入顺序回传，保留重复 ID；空 → {"list":[]}
        if not ids:
            return {"list": []}
        result = []
        for video_id in ids:
            vid = str(video_id).strip()
            html = self._req_text(self.host + "/index.php/vod/detail/id/%s.html" % vid)
            if not html:
                html = self._req_text(
                    self.host + "/index.php/vod/play/id/%s/sid/1/nid/1.html" % vid
                )
            name = vid
            pic = ""
            if html:
                name = self._name_from_html(html, vid)
                pic = self._abs(self._first(re.findall(
                    r"/upload/vod/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)", html
                )))
            # 稳定集数 ID：{vod_id}|{sid}|{nid}，播放时再换实时 URL
            result.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_play_from": "默认",
                "vod_play_url": "正片$%s|1|1" % vid,
            })
        return {"list": result}

    def playerContent(self, flag, id, vipFlags):
        # 稳定 ID → 当前 m3u8；不把过期 URL 写进 detail
        parts = str(id or "").split("|")
        if len(parts) == 3:
            vid, sid, nid = parts[0], parts[1], parts[2]
        else:
            vid, sid, nid = str(id or ""), "1", "1"

        html = self._req_text(
            self.host + "/index.php/vod/play/id/%s/sid/%s/nid/%s.html" % (vid, sid, nid)
        )
        url = self._play_url_from_html(html)
        if not url:
            return {"parse": 0, "url": "", "msg": "未解析到播放地址"}
        return {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": self.headers.get("User-Agent", ""),
                "Referer": self.host + "/",
            },
        }

    def destroy(self):
        pass

    # ----- 站点请求（仅 self.net）-----

    def _ajax_list(self, tid, pg):
        params = {"mid": "1", "page": str(pg)}
        if tid and tid not in ("0", "all"):
            params["tid"] = str(tid)
        url = self.host + "/index.php/ajax/data"
        try:
            data = self.net.json(url, {
                "headers": self.headers,
                "params": params,
                "timeout": 20000,
                "callTimeout": 20000,
            })
            if isinstance(data, dict) and int(data.get("code") or 0) == 1:
                return data
        except Exception:
            pass
        # 回退 req
        try:
            q = "&".join("%s=%s" % (k, params[k]) for k in params)
            resp = self.net.req(url + "?" + q, {
                "headers": self.headers,
                "timeout": 20000,
                "callTimeout": 20000,
            })
            if isinstance(resp, dict) and not resp.get("error"):
                body = resp.get("content") or ""
                if isinstance(body, bytes):
                    body = body.decode("utf-8", "ignore")
                data = json.loads(body)
                if int(data.get("code") or 0) == 1:
                    return data
        except Exception:
            pass
        return None

    def _ajax_tid_ok(self, tid):
        data = self._ajax_list(tid, "1")
        if not data:
            return False
        rows = data.get("list") or []
        if not rows:
            return False
        return str(tid) in {str(r.get("type_id")) for r in rows}

    def _html_list(self, tid, pg):
        if tid in ("0", "all", ""):
            tid = "21"
        if str(pg) == "1":
            path = "/index.php/vod/type/id/%s.html" % tid
        else:
            path = "/index.php/vod/type/id/%s/page/%s.html" % (tid, pg)
        html = self._req_text(self.host + path)
        if not html:
            return [], 0
        items = []
        seen = set()
        for block in re.split(r'class="video-elem"', html)[1:]:
            ids = re.findall(r"/index\.php/vod/play/id/(\d+)/sid/\d+/nid/\d+\.html", block)
            if not ids:
                continue
            vid = ids[0]
            if vid in seen:
                continue
            name = self._first(re.findall(r'class="title[^"]*"[^>]*>([^<]+)<', block))
            pic = self._first(re.findall(
                r"background-image:\s*url\(['\"]?([^'\"]+)['\"]?\)", block
            ))
            if not name:
                continue
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": name.strip(),
                "vod_pic": self._abs(pic),
            })
        total = 0
        m = re.search(r"共计\s*(\d+)\s*个视频", html)
        if m:
            total = int(m.group(1))
        return items, total

    def _req_text(self, url):
        try:
            resp = self.net.req(url, {
                "headers": {
                    "User-Agent": self.headers.get("User-Agent", ""),
                    "Referer": self.host + "/",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                },
                "timeout": 20000,
                "callTimeout": 20000,
            })
        except Exception:
            return ""
        if not isinstance(resp, dict) or resp.get("error"):
            return ""
        try:
            if resp.get("code") is not None and int(resp["code"]) >= 400:
                return ""
        except Exception:
            pass
        content = resp.get("content")
        if content is None:
            return ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content)

    def _map_cards(self, rows):
        items = []
        for row in rows:
            vid = str(row.get("vod_id") or "").strip()
            if not vid:
                continue
            items.append({
                "vod_id": vid,
                "vod_name": str(row.get("vod_name") or vid),
                "vod_pic": self._abs(str(row.get("vod_pic") or "")),
                "vod_remarks": str(row.get("vod_remarks") or ""),
            })
        return items

    def _play_url_from_html(self, html):
        if not html:
            return ""
        m = re.search(r"player_aaaa\s*=\s*(\{.*?})\s*</script>", html, re.S)
        if not m:
            m = re.search(r"player_aaaa\s*=\s*(\{[^;]+})", html)
        if not m:
            return ""
        try:
            data = json.loads(m.group(1))
        except Exception:
            return ""
        url = str(data.get("url") or "").strip()
        try:
            enc = int(data.get("encrypt") or 0)
        except Exception:
            enc = 0
        if enc == 1:
            url = unquote(url)
        elif enc == 2:
            try:
                import base64
                url = unquote(base64.b64decode(url).decode("utf-8", "ignore"))
            except Exception:
                return ""
        return url

    def _name_from_html(self, html, vid):
        name = self._first(
            re.findall(r'class="title[^"]*"[^>]*>([^<]+)<', html)
            + re.findall(r"<title>([^<]+)</title>", html)
        )
        if name:
            name = re.split(r"详情|在线播放|第\d+集|\s*-\s*好莱|\s*-\s*高清", name)[0].strip()
        return name or vid

    def _abs(self, path):
        if not path:
            return ""
        path = str(path).strip().strip("'\"")
        if path.startswith("//"):
            return "https:" + path
        if path.startswith("http"):
            return path
        return urljoin(self.host + "/", path)

    @staticmethod
    def _first(seq):
        for x in seq:
            if x and str(x).strip():
                return str(x).strip()
        return ""
