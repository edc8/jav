# -*- coding: utf-8 -*-
import sys
import re
import json
sys.path.append('..')
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        pass
try:
    import requests
except Exception:
    requests = None

API = 'https://spiderscloudcn2.51111666.com'
headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
}


class Spider(_BaseSpider):
    def getName(self):
        return "熊猫视频"

    def getDependence(self):
        return []

    def init(self, extend=""):
        pass

    def isVideoFormat(self, url):
        return bool(url) and any(x in str(url).lower()
                                  for x in ('.m3u8', '.mp4', '.ts', '.mkv', '.webm'))

    def manualVideoCheck(self):
        return False

    def _post(self, path, data):
        if requests is None:
            return {}
        try:
            res = requests.post(API + path, headers=headerx, json=data, timeout=8)
            res.encoding = "utf-8"
            out = json.loads(res.text)
            return out if isinstance(out, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _videos(items):
        videos = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            name = re.sub(r'(.*?)-(.*?)-\d+\s+', '',
                          str(item.get('vod_name') or '').replace("yy8ycom", ""))
            videos.append({
                "vod_id": str(item.get('id') or '') + '#' + str(item.get('vod_server_id') or ''),
                "vod_name": name,
                "vod_pic": item.get('vod_pic') or '',
                "vod_remarks": '',
            })
        return videos

    def _list(self, type_id, page, content="", page_size=20):
        data = self._post('/forward', {
            "command": "WEB_GET_INFO",
            "pageNumber": page,
            "RecordsPage": page_size,
            "typeId": str(type_id),
            "typeMid": "1",
            "languageType": "CN",
            "content": content,
            "type": "1",
        })
        return self._videos((data.get("data") or {}).get("resultList"))

    def homeContent(self, filter):
        data = self._post('/getDataInit',
                          {"name": "John", "age": 31, "city": "New York"})
        classes = []
        for item in (data.get("data") or {}).get("menu0ListMap") or []:
            if not isinstance(item, dict):
                continue
            if item.get('typeName') in ("传媒", "视频", "电影"):
                for item1 in item.get('menu2List') or []:
                    if isinstance(item1, dict):
                        classes.append({'type_id': item1.get('typeId2'),
                                        'type_name': item1.get('typeName2')})
        return {'class': classes, 'filters': {}}

    def homeVideoContent(self):
        return {'list': self._list("24", 1)}

    def categoryContent(self, cid, pg, filter, ext):
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        videos = self._list(cid, pg)
        return {'list': videos, 'page': pg,
                'pagecount': pg + 1 if videos else pg,
                'limit': 20, 'total': 0}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        did = str(ids[0] if isinstance(ids, (list, tuple)) else ids)
        cid, _, svid = did.partition("#")
        init_data = self._post('/getDataInit',
                               {"name": "John", "age": 31, "city": "New York"})
        data = self._post('/forward', {
            "command": "WEB_GET_INFO_DETAIL",
            "type_Mid": "1",
            "id": cid,
            "languageType": "CN",
        })
        result = (data.get('data') or {}).get("result") or {}
        vod_url = str(result.get("vod_url") or "")
        link_map = (init_data.get('data') or {}).get('macVodLinkMap') or {}
        prefix = ""
        if svid and isinstance(link_map.get(svid), dict):
            prefix = str(link_map[svid].get('LINK_2') or "")
        purl = prefix + vod_url if vod_url else ""
        return {'list': [{
            "vod_id": did,
            "vod_name": str(result.get("vod_name") or "熊猫视频"),
            "vod_pic": str(result.get("vod_pic") or ""),
            "vod_remarks": "",
            "vod_content": str(result.get("vod_blurb") or ""),
            "vod_play_from": "直链播放",
            "vod_play_url": ("正片$" + purl) if purl else "",
        }]}

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0, "playUrl": '', "url": id, "header": headerx}

    def searchContentPage(self, key, quick, page):
        try:
            page = max(1, int(page))
        except Exception:
            page = 1
        videos = self._list("0", page, content=key)
        return {'list': videos, 'page': page,
                'pagecount': page + 1 if videos else page,
                'limit': 20, 'total': 0}

    def searchContent(self, key, quick, page='1'):
        return self.searchContentPage(key, quick, page or '1')

    def localProxy(self, params):
        return [404, "text/plain", ""]
