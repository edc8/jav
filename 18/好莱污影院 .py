# -*- coding: utf-8 -*-
"""FongMi Python Spider — https://boutiquefire.xyz (MacCMS HTML)

已核实：分类列表、播放页 player_aaaa encrypt=1（百分号编码 m3u8）。
搜索接口服务端关闭，searchContent 返回空。
可用 ext 覆盖 host，例如: {"host":"https://boutiquefire.xyz"}
"""

import json
import re
from urllib.parse import unquote, urljoin

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def init(self, extend=""):
        self.host = "https://boutiquefire.xyz"
        self.page_size = 48
        self.timeout = 20000
        self.classes = [
            {"type_id": "20", "type_name": "国产视频"},
            {"type_id": "21", "type_name": "中文字幕"},
        ]

        if isinstance(extend, str) and extend.strip():
            try:
                opts = json.loads(extend)
                if isinstance(opts, dict) and opts.get("host"):
                    self.host = str(opts["host"]).rstrip("/")
            except Exception:
                pass

        ua = ""
        try:
            ua = self.net.getUserAgent() or ""
        except Exception:
            ua = ""
        if not ua:
            ua = (
                "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
            )
        self.headers = {
            "User-Agent": ua,
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def homeContent(self, filter):
        return {"class": list(self.classes)}

    def homeVideoContent(self):
        return self.categoryContent("20", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or "1")
        tid = str(tid or "").strip()
        if not tid:
            return self._page([], pg, 0)

        if pg == "1":
            path = "/index.php/vod/type/id/%s.html" % tid
        else:
            path = "/index.php/vod/type/id/%s/page/%s.html" % (tid, pg)

        html = self._get_html(self.host + path)
        items = self._parse_list(html) if html else []
        total = self._parse_total(html) if html else 0
        if not total:
            total = (max(int(pg), 1) - 1) * self.page_size + len(items)
            if len(items) >= self.page_size:
                total += self.page_size
        return self._page(items, pg, total)

    def searchContent(self, key, quick, pg="1"):
        # 站点搜索已关闭（系统提示 / suggest code 999）
        return self._page([], pg, 0)

    def detailContent(self, ids):
        result = []
        for raw in ids:
            vid = str(raw).strip()
            if not vid:
                continue
            html = self._get_html(self.host + "/index.php/vod/detail/id/%s.html" % vid)
            if not html or "player_aaaa" not in html and "vod/play/id/%s" % vid not in html:
                html = self._get_html(
                    self.host + "/index.php/vod/play/id/%s/sid/1/nid/1.html" % vid
                )
            if not html:
                result.append({
                    "vod_id": vid,
                    "vod_name": vid,
                    "vod_play_from": "默认",
                    "vod_play_url": "正片$%s|1|1" % vid,
                })
                continue

            name = self._pick_name(html, vid)
            pic = self._abs(self._first(re.findall(
                r"/upload/vod/[^\"'\s<>]+\.(?:jpg|jpeg|png|webp)", html
            )))
            pairs = re.findall(
                r"/index\.php/vod/play/id/%s/sid/(\d+)/nid/(\d+)\.html" % re.escape(vid),
                html,
            )
            if not pairs:
                pairs = [("1", "1")]
            seen = set()
            eps = []
            for sid, nid in pairs:
                if (sid, nid) in seen:
                    continue
                seen.add((sid, nid))
                label = "第%s集" % nid if len(pairs) > 1 else "正片"
                eps.append("%s$%s|%s|%s" % (label, vid, sid, nid))
            result.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_play_from": "默认",
                "vod_play_url": "#".join(eps),
            })
        return {"list": result}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id or "").split("|")
        if len(parts) == 3:
            vid, sid, nid = parts[0], parts[1], parts[2]
        else:
            vid, sid, nid = str(id or ""), "1", "1"

        html = self._get_html(
            self.host + "/index.php/vod/play/id/%s/sid/%s/nid/%s.html" % (vid, sid, nid)
        )
        if not html:
            return {"parse": 0, "url": "", "msg": "播放页请求失败"}

        data = self._parse_player(html)
        if not data:
            return {"parse": 0, "url": "", "msg": "未解析到 player_aaaa"}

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
                pass

        if not url:
            return {"parse": 0, "url": "", "msg": "播放地址为空"}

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

    # ---------------- helpers ----------------

    def _page(self, items, pg, total):
        try:
            return self.page(items, pg, self.page_size, total)
        except Exception:
            pg_i = max(1, int(pg or 1))
            limit = self.page_size
            pagecount = max(1, (int(total) + limit - 1) // limit) if total else 1
            return {
                "list": items,
                "page": pg_i,
                "pagecount": pagecount,
                "limit": limit,
                "total": int(total or len(items)),
            }

    def _get_html(self, url):
        # 兼容不同宿主对 net.req 返回结构的差异
        try:
            resp = self.net.req(
                url,
                {
                    "headers": self.headers,
                    "timeout": self.timeout,
                    "callTimeout": self.timeout,
                },
            )
        except Exception:
            try:
                # 少数环境仅有 get
                text = self.net.get(url, self.headers)
                return text if isinstance(text, str) else ""
            except Exception:
                return ""

        if not isinstance(resp, dict):
            if isinstance(resp, str):
                return resp
            if isinstance(resp, bytes):
                return resp.decode("utf-8", "ignore")
            return ""

        if resp.get("error"):
            return ""
        code = resp.get("code")
        try:
            if code is not None and int(code) >= 400:
                return ""
        except Exception:
            pass

        content = resp.get("content")
        if content is None:
            content = resp.get("body") or resp.get("data") or ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content) if content is not None else ""

    def _parse_list(self, html):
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
            if not name:
                name = self._first(re.findall(r">([^<]{4,120})</a>", block))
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
        if items:
            return items

        for m in re.finditer(
            r'href="/index\.php/vod/play/id/(\d+)/sid/\d+/nid/\d+\.html"[^>]*>([^<]{2,120})<',
            html,
        ):
            vid, name = m.group(1), m.group(2).strip()
            if not name or vid in seen:
                continue
            seen.add(vid)
            items.append({"vod_id": vid, "vod_name": name, "vod_pic": ""})
        return items

    def _parse_total(self, html):
        m = re.search(r"共计\s*(\d+)\s*个视频", html or "")
        return int(m.group(1)) if m else 0

    def _parse_player(self, html):
        m = re.search(r"player_aaaa\s*=\s*(\{.*?})\s*</script>", html or "", re.S)
        if not m:
            m = re.search(r"player_aaaa\s*=\s*(\{[^;]+})", html or "")
        if not m:
            return None
        try:
            return json.loads(m.group(1))
        except Exception:
            return None

    def _pick_name(self, html, vid):
        name = self._first(
            re.findall(r'class="title[^"]*"[^>]*>([^<]+)<', html)
            + re.findall(r"<h2[^>]*>([^<]+)</h2>", html)
            + re.findall(r"<title>([^<]+)</title>", html)
        )
        if name:
            name = re.split(r"详情|在线播放|第\d+集|\s*-\s*好莱|\s*-\s*高清", name)[0].strip()
        return name or vid

    def _abs(self, path):
        if not path:
            return ""
        path = path.strip().strip("'\"")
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
