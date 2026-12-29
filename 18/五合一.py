# -*- coding: utf-8 -*-
# 五合一/蝴蝶影视 edj.352963.xyz
# 探站(2026-12-29): 页面为反转 base64 加密壳, 解密后含 j_b64 JSON;
# 分类 /list.php?id={cid}&page={pg}, 详情 /video.php?id={id} (j_b64.m3/cdn),
# 搜索 /search.php?content={key}&type=1
import re
import json
import base64
from urllib.parse import quote, urljoin

import requests
from base.spider import Spider

HOST = "https://edj.352963.xyz"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
CATS = [
    ("200015", "国产精品"), ("120015", "国产传媒"), ("130015", "外围探花"),
    ("140015", "大神作品"), ("180015", "网黄女神"), ("190015", "良家人妻"),
    ("160015", "直播大秀"), ("150015", "夫妻交换"), ("170015", "绿帽淫妻"),
    ("210015", "近亲乱伦"), ("100015", "强奸迷奸"), ("110015", "亚洲媚黑"),
    ("230015", "港台三级"), ("240015", "情侣泄密"), ("250015", "浴室偷拍"),
    ("260015", "酒店偷拍"), ("270015", "女性按摩"), ("280015", "街拍抄底"),
    ("290015", "家庭监控"), ("300015", "激情艳舞"), ("310015", "模特私拍"),
    ("320015", "裸贷裸条"), ("330015", "字母调教"), ("340015", "捆绑绳艺"),
    ("350015", "变态重口"), ("360015", "户外露出"), ("370015", "男女直播"),
    ("380015", "学妹直播"), ("390015", "美女直播"), ("400015", "户外直播"),
    ("410015", "淫乱直播"), ("420015", "直播精品"), ("220015", "日韩伦理"),
    ("470015", "网红流出"), ("490015", "x福利姬"), ("480015", "金主定制"),
    ("440015", "丝足诱惑"), ("460015", "成人动漫"), ("430015", "TSCD变性"),
    ("450015", "厕拍偷拍"), ("10016", "国产专区"), ("20016", "日本有码"),
    ("30016", "日本无码"), ("40016", "欧美色情"), ("50016", "传媒作品"),
    ("60016", "探花直播"),
]


class Spider(Spider):
    def getDependence(self):
        return []

    def init(self, extend=""):
        self.host = HOST
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
        return self

    def getName(self):
        return "五合一"

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def _get(self, url):
        try:
            r = requests.get(url, headers=self.headers, timeout=8)
            r.encoding = "utf-8"
            return r.text if r.status_code == 200 else ""
        except Exception:
            return ""

    @staticmethod
    def _decrypt(html_text):
        m = re.search(r"'([A-Za-z0-9+/=]{100,})'", html_text or "")
        if not m:
            return html_text or ""
        try:
            return base64.b64decode(m.group(1)[::-1]).decode("utf-8", "ignore")
        except Exception:
            return html_text or ""

    def _jdata(self, url):
        plain = self._decrypt(self._get(url))
        m = re.search(r"j_b64\s*=\s*'([A-Za-z0-9+/=]+)'", plain)
        if not m:
            return {}
        try:
            return json.loads(base64.b64decode(m.group(1)).decode("utf-8", "ignore"))
        except Exception:
            return {}

    def _items(self, data):
        out, seen = [], set()
        groups = data.get("l") or {}
        if isinstance(groups, list):
            groups = {"a": groups}
        for arr in groups.values():
            if not isinstance(arr, list):
                continue
            for it in arr:
                if not isinstance(it, dict):
                    continue
                title, url = it.get("title", ""), it.get("url", "")
                if not title or not url or url in seen:
                    continue
                seen.add(url)
                pack = base64.urlsafe_b64encode(json.dumps(
                    {"t": title, "p": it.get("pic", ""), "u": url},
                    ensure_ascii=False).encode()).decode().rstrip("=")
                out.append({"vod_id": "vpack_" + pack, "vod_name": title,
                            "vod_pic": it.get("pic", ""),
                            "vod_remarks": str(it.get("duration", "") or "")})
        return out

    def homeContent(self, filter):
        return {"class": [{"type_id": c, "type_name": n} for c, n in CATS]}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        data = self._jdata("%s/list.php?id=%s&page=%d" % (HOST, tid, page))
        items = self._items(data)
        total_pages = page
        try:
            total_pages = int((data.get("p") or {}).get("t") or page)
        except Exception:
            pass
        return {"list": items, "page": page, "pagecount": max(total_pages, page),
                "limit": len(items), "total": total_pages * max(len(items), 1)}

    def detailContent(self, ids):
        raw = str(ids[0]) if isinstance(ids, (list, tuple)) and ids else str(ids)
        title, pic, url = "正片播放", "", raw
        if raw.startswith("vpack_"):
            try:
                b = raw[6:]
                info = json.loads(base64.urlsafe_b64decode(
                    b + "=" * (-len(b) % 4)).decode("utf-8", "ignore"))
                title, pic, url = info.get("t", title), info.get("p", ""), info.get("u", raw)
            except Exception:
                pass
        full = url if url.startswith("http") else urljoin(HOST + "/", url.lstrip("/"))
        data = self._jdata(full)
        froms, urls = [], []
        m3 = data.get("m3", "")
        if m3 and str(m3).startswith("http"):
            froms.append("极速直链")
            urls.append("正片$" + str(m3))
        for i, cdn in enumerate(data.get("cdn") or []):
            if isinstance(cdn, dict) and cdn.get("url"):
                froms.append(str(cdn.get("name") or "线路%d" % (i + 1)))
                urls.append("正片$" + str(cdn["url"]))
        if not urls:
            froms, urls = ["默认线路"], ["正片$" + full]
        return {"list": [{"vod_id": raw, "vod_name": title, "vod_pic": pic,
                          "vod_play_from": "$$$".join(froms),
                          "vod_play_url": "$$$".join(urls)}]}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg)) if str(pg).isdigit() else 1
        url = "%s/search.php?content=%s&type=1" % (HOST, quote(str(key)))
        if page > 1:
            url += "&page=%d" % page
        raw = self._get(url)
        m = re.search(r'list\.php\?id=(\d+)', raw.replace("\\u0026", "&").replace("\\/", "/"))
        if m:
            url = "%s/list.php?id=%s&page=%d" % (HOST, m.group(1), page)
            items = self._items(self._jdata(url))
        else:
            items = self._items(self._jdata(url))
        return {"list": items, "page": page,
                "pagecount": page + 1 if len(items) >= 20 else page,
                "limit": len(items), "total": len(items)}

    def playerContent(self, flag, id, vipFlags):
        url = str(id).strip()
        header = {"User-Agent": UA, "Referer": HOST + "/"}
        if "/api.php" in url:
            try:
                data = requests.get(url, headers=header, timeout=8).json()
                url = data.get("m3u8Url") or data.get("url") or url
            except Exception:
                pass
        direct = self.isVideoFormat(url)
        return {"parse": 0 if direct else 1, "playUrl": "", "url": url, "header": header}

    def localProxy(self, param):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

    def destroy(self):
        pass
