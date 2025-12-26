import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
from urllib.parse import urljoin
import warnings
import re
from datetime import datetime

warnings.filterwarnings('ignore', category=DeprecationWarning)

class SuumoScraper:
    def __init__(self, area_keyword):
        """
        初期化
        :param area_keyword: 検索エリア（例：世田谷区下馬）
        """
        self.area_keyword = area_keyword
        self.base_url = "https://suumo.jp"

        # area_keywordから検索URLを自動生成
        self.search_url = self.generate_search_url(area_keyword)

        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0'
        ]
        self.properties = []

    def generate_search_url(self, area_keyword):
        """
        エリアキーワードから検索URLを生成

        :param area_keyword: 検索エリア（例：世田谷区下馬）
        :return: 検索URL
        """
        from urllib.parse import quote

        # 日本語をURLエンコード
        encoded_keyword = quote(area_keyword)

        # Suumoの中古一戸建て検索URLを生成
        search_url = f"https://suumo.jp/jj/bukken/ichiran/JJ010FJ001/?ar=030&bs=021&fw={encoded_keyword}"

        return search_url

    def get_headers(self):
        """ランダムなUser-Agentを返す"""
        return {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }

    def build_search_url(self, page=1):
        """検索URLを構築（ページネーション対応）"""
        if page > 1:
            if '?' in self.search_url:
                return f"{self.search_url}&page={page}"
            else:
                return f"{self.search_url}?page={page}"
        return self.search_url

    def get_property_list_page(self, url):
        """物件一覧ページを取得"""
        try:
            response = requests.get(url, headers=self.get_headers(), timeout=10)
            response.encoding = response.apparent_encoding

            if response.status_code == 200:
                return BeautifulSoup(response.content, 'html.parser')
            else:
                print(f"ページ取得エラー: ステータスコード {response.status_code}")
                return None
        except Exception as e:
            print(f"リクエストエラー: {e}")
            return None

    def extract_property_links(self, soup):
        """物件詳細ページのリンクを抽出"""
        links = []
        try:
            property_units = soup.find_all('div', class_='property_unit')

            print(f"  [リンク抽出] property_unit要素: {len(property_units)}件")

            for unit in property_units:
                link_tag = unit.find('a', href=True)
                if link_tag:
                    href = link_tag.get('href', '')
                    if href and not href.startswith('#') and not href.startswith('javascript'):
                        detail_url = urljoin(self.base_url, href)
                        if detail_url not in links:
                            links.append(detail_url)

            if not links:
                print(f"  [リンク抽出] property_unitで見つからず、h2/h3タグを探索...")

                for tag in ['h2', 'h3']:
                    headers = soup.find_all(tag, class_=lambda x: x and 'property' in str(x).lower())
                    for header in headers:
                        link = header.find('a', href=True)
                        if link:
                            href = link.get('href', '')
                            if href and not href.startswith('#'):
                                detail_url = urljoin(self.base_url, href)
                                if detail_url not in links:
                                    links.append(detail_url)

        except Exception as e:
            print(f"  [エラー] リンク抽出エラー: {e}")

        return links

    def extract_property_details(self, url):
        """物件詳細ページから情報を抽出"""
        try:
            time.sleep(random.uniform(1.5, 3.0))

            soup = self.get_property_list_page(url)
            if not soup:
                return None

            # 所在地を取得
            address = self.extract_address(soup)

            # 物件名を所在地から生成（都道府県を除外）
            property_name = self.generate_property_name(address)

            # 私道負担・道路情報を取得
            shido_burden, road = self.extract_road_info(soup)

            # 沿線・駅情報とバスフラグを取得
            station_info, bus_flag = self.extract_station(soup)

            property_data = {
                'snapshot_date': datetime.now().strftime('%Y-%m-%d'),
                '物件名': property_name,
                '販売価格': self.extract_price(soup),
                '所在地': address,
                '沿線・駅': station_info,  # 整形済みの駅情報
                'バスフラグ': bus_flag,  # 追加
                '土地面積': self.extract_area(soup, '土地面積'),
                '建物面積': self.extract_area(soup, '建物面積'),
                '間取り': self.extract_layout(soup),
                '築年月': self.extract_age(soup),
                '土地権利': self.extract_land_rights(soup),
                '私道負担': shido_burden,
                '道路': road,
                '物件詳細URL': url
            }

            return property_data

        except Exception as e:
            print(f"詳細抽出エラー ({url}): {e}")
            return None

    def generate_property_name(self, address):
        """
        所在地から物件名を生成（都道府県を除外）

        入力例: 東京都世田谷区下馬３
        出力例: 世田谷区下馬３

        入力例: 神奈川県横浜市中区本町１丁目
        出力例: 横浜市中区本町１丁目
        """
        if not address:
            return None

        try:
            # 都道府県のリスト
            prefectures = [
                '北海道',
                '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県', '静岡県', '愛知県',
                '三重県', '滋賀県', '京都府', '大阪府', '兵庫県', '奈良県', '和歌山県',
                '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                '徳島県', '香川県', '愛媛県', '高知県',
                '福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県'
            ]

            # 都道府県を除外
            for prefecture in prefectures:
                if address.startswith(prefecture):
                    # 都道府県を除いた部分を返す
                    property_name = address[len(prefecture):]
                    return property_name.strip()

            # 都道府県が見つからない場合は元の住所を返す
            return address

        except Exception as e:
            print(f"    ✗ 物件名生成エラー: {e}")
            return address

    def safe_extract(self, soup, tag, **kwargs):
        """安全にテキストを抽出"""
        try:
            element = soup.find(tag, **kwargs)
            return element.get_text(strip=True) if element else None
        except:
            return None

    def convert_price_to_number(self, price_text):
        """
        価格テキストを数値に変換
        入力例: 1億3990万円[□支払シミュレーション]
        出力例: 139900000
        """
        try:
            # 不要な文字を削除
            price_text = re.sub(r'\[.*?\]', '', price_text)
            price_text = price_text.replace('円', '').replace(',', '').strip()

            # 億・万の処理
            total = 0

            # 「億」の処理
            if '億' in price_text:
                oku_match = re.search(r'(\d+(?:\.\d+)?)億', price_text)
                if oku_match:
                    oku_value = float(oku_match.group(1))
                    total += oku_value * 100000000
                    price_text = price_text.replace(oku_match.group(0), '')

            # 「万」の処理
            if '万' in price_text:
                man_match = re.search(r'(\d+(?:\.\d+)?)万', price_text)
                if man_match:
                    man_value = float(man_match.group(1))
                    total += man_value * 10000
                    price_text = price_text.replace(man_match.group(0), '')

            # 残りの数値（円単位）
            remaining = re.sub(r'[^\d.]', '', price_text)
            if remaining:
                total += float(remaining)

            # 整数に変換して返す
            return int(total)

        except Exception as e:
            print(f"    ✗ 価格変換エラー ({price_text}): {e}")
            return None

    def extract_price(self, soup):
        """価格を抽出して数値に変換"""
        try:
            raw_price = None

            # パターン1: 価格表示の一般的なクラス
            price_elem = soup.find('span', class_='price') or \
                        soup.find('div', class_='price') or \
                        soup.find('dd', class_='property_view_note-list--value_price')

            if price_elem:
                raw_price = price_elem.get_text(strip=True)

            # パターン2: tableから抽出（ヒント付き）
            if not raw_price:
                tables = soup.find_all('table')
                for table in tables:
                    rows = table.find_all('tr')
                    for row in rows:
                        th = row.find('th')
                        if th:
                            th_text = th.get_text(strip=True)
                            if '価格' in th_text or '販売価格' in th_text:
                                td = row.find('td')
                                if td:
                                    raw_price = td.get_text(strip=True)
                                    break
                    if raw_price:
                        break

            # 価格を数値に変換
            if raw_price:
                return self.convert_price_to_number(raw_price)

        except Exception as e:
            print(f"    ✗ 価格抽出エラー: {e}")

        return None

    def extract_address(self, soup):
        """住所を抽出"""
        try:
            # パターン1: table形式
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th and '所在地' in th.get_text():
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)

            # パターン2: dl形式
            dls = soup.find_all('dl')
            for dl in dls:
                dt = dl.find('dt')
                if dt and '所在地' in dt.get_text():
                    dd = dl.find('dd')
                    if dd:
                        return dd.get_text(strip=True)

            # パターン3: 住所を含むテキストから抽出
            address_pattern = r'(東京都|神奈川県|埼玉県|千葉県)[^\[]+(?:\[|$)'
            page_text = soup.get_text()
            match = re.search(address_pattern, page_text)
            if match:
                return match.group(0).replace('[', '').strip()

        except:
            pass
        return None

    def format_station_info(self, raw_text):
        """
        交通情報を整形（バス対応版）

        入力例1: 東急東横線「学芸大学」歩15分
        出力例1: ('学芸大学 徒歩15分', 'N')

        入力例2: 東急田園都市線「溝の口」バス24分初山歩7分
        出力例2: ('溝の口 バス24分初山 徒歩7分', 'Y')

        入力例3: 東急東横線「学芸大学」歩15分[ 乗り換え案内 ]東急田園都市線「三軒茶屋」歩18分
        出力例3: ('学芸大学 徒歩15分 / 三軒茶屋 徒歩18分', 'N')
        """
        try:
            has_bus = False
            formatted_stations = []

            # 「駅名」と移動手段（徒歩/バス）のパターンを抽出
            # パターン1: 「駅名」歩○分
            # パターン2: 「駅名」バス○分○○歩○分

            # まず駅名を抽出
            station_pattern = r'「([^」]+)」'
            stations = re.findall(station_pattern, raw_text)

            if not stations:
                return (raw_text, 'N')

            # 各駅について情報を抽出
            for station_name in stations:
                # 駅名の後のテキストを取得
                station_index = raw_text.find(f'「{station_name}」')
                if station_index == -1:
                    continue

                # 駅名の後のテキスト（次の駅名または終端まで）
                after_station = raw_text[station_index + len(f'「{station_name}」'):]

                # 次の駅名の位置を探す
                next_station_match = re.search(r'「[^」]+」', after_station)
                if next_station_match:
                    after_station = after_station[:next_station_match.start()]

                # バスと徒歩の情報を抽出
                bus_info = None
                walk_info = None

                # バス情報を探す
                bus_match = re.search(r'バス\s*(\d+)分', after_station)
                if bus_match:
                    has_bus = True
                    bus_minutes = bus_match.group(1)

                    # バス停名を探す（バス○分の後、歩○分の前）
                    bus_stop_match = re.search(r'バス\s*\d+分\s*([^\s歩]+)', after_station)
                    if bus_stop_match:
                        bus_stop = bus_stop_match.group(1)
                        bus_info = f"バス{bus_minutes}分{bus_stop}"
                    else:
                        bus_info = f"バス{bus_minutes}分"

                # 徒歩情報を探す
                walk_match = re.search(r'(?:歩|徒歩)\s*(\d+)分', after_station)
                if walk_match:
                    walk_minutes = walk_match.group(1)
                    walk_info = f"徒歩{walk_minutes}分"

                # 駅情報を組み立て
                station_info_parts = [station_name]
                if bus_info:
                    station_info_parts.append(bus_info)
                if walk_info:
                    station_info_parts.append(walk_info)

                formatted_stations.append(' '.join(station_info_parts))

            # 複数駅がある場合はスラッシュで区切る
            result = ' / '.join(formatted_stations)
            bus_flag = 'Y' if has_bus else 'N'

            return (result, bus_flag)

        except Exception as e:
            print(f"    ✗ 交通情報整形エラー: {e}")
            return (raw_text, 'N')

    def extract_station(self, soup):
        """
        沿線・駅情報を抽出（バスフラグ対応版）

        戻り値: (駅情報, バスフラグ)のタプル
        """
        try:
            # 方法1: table形式（ヒント付き）
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if any(keyword in th_text for keyword in ['交通', '沿線', 'アクセス', '最寄駅']):
                            td = row.find('td')
                            if td:
                                value = td.get_text(strip=True)
                                if value and value != '-':
                                    # 駅名とバスフラグを抽出して整形
                                    station_info, bus_flag = self.format_station_info(value)
                                    return (station_info, bus_flag)

            # 方法2: dl/dt/dd形式
            dls = soup.find_all('dl')
            for dl in dls:
                dts = dl.find_all('dt')
                dds = dl.find_all('dd')
                for dt, dd in zip(dts, dds):
                    dt_text = dt.get_text(strip=True)
                    if any(keyword in dt_text for keyword in ['交通', '沿線', 'アクセス', '最寄駅']):
                        value = dd.get_text(strip=True)
                        if value and value != '-':
                            station_info, bus_flag = self.format_station_info(value)
                            return (station_info, bus_flag)

            # 方法3: 正規表現で駅名パターンを探す
            page_text = soup.get_text()
            station_pattern = r'「([^」]+)」\s*(?:歩|徒歩|バス)?\s*(\d+)分'
            match = re.search(station_pattern, page_text)
            if match:
                station_name = match.group(1)
                minutes = match.group(2)
                # バスかどうかを判定
                if 'バス' in page_text[max(0, match.start() - 10):match.end()]:
                    return (f"{station_name} バス{minutes}分", 'Y')
                else:
                    return (f"{station_name} 徒歩{minutes}分", 'N')

        except Exception as e:
            print(f"    ✗ 交通情報抽出エラー: {e}")

        return (None, 'N')

    def extract_area(self, soup, area_type):
        """面積を抽出（改善版 - より柔軟なパターンマッチング）"""

        # 検索キーワードの定義
        if area_type == '建物面積':
            keywords = ['建物面積']
        elif area_type == '土地面積':
            keywords = ['土地面積', '敷地面積']
        else:
            keywords = [area_type]

        try:
            # 方法1: span/pタグから正規表現で抽出（登記・実測対応）
            for tag_name in ['span', 'p', 'div']:
                elements = soup.find_all(tag_name)
                for elem in elements:
                    text = elem.get_text(strip=True)

                    # キーワードが含まれているか確認
                    for keyword in keywords:
                        if keyword in text:
                            # パターン1: キーワード直後に数値（建物面積97.5m2）
                            pattern1 = rf'{keyword}\s*(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)(?:\s*[（(][^)）]*[)）])?'
                            match = re.search(pattern1, text)
                            if match:
                                value = match.group(1)
                                # 単位を付けて返す
                                if 'm²' in text or 'm2' in text or '㎡' in text:
                                    result = f"{value}m²"
                                elif '坪' in text:
                                    result = f"{value}坪"
                                else:
                                    result = value
                                return result

                            # パターン2: キーワードと数値の間に改行や空白がある場合
                            # 「建物面積」の後に続くテキストから数値を探す
                            keyword_index = text.find(keyword)
                            if keyword_index != -1:
                                # キーワード以降のテキストを取得
                                after_keyword = text[keyword_index + len(keyword):]
                                # 数値パターンを探す（最初の100文字以内）
                                pattern2 = r'(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)'
                                match = re.search(pattern2, after_keyword[:100])
                                if match:
                                    value = match.group(1)
                                    if 'm²' in after_keyword or 'm2' in after_keyword or '㎡' in after_keyword:
                                        result = f"{value}m²"
                                    elif '坪' in after_keyword:
                                        result = f"{value}坪"
                                    else:
                                        result = value
                                    return result

            # 方法2: table形式（ヒント付き）
            hint_keyword = f"{area_type}ヒント"
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if hint_keyword in th_text or any(keyword in th_text for keyword in keywords):
                            td = row.find('td')
                            if td:
                                value = td.get_text(strip=True)
                                if value and value != '-':
                                    # 数値部分を抽出（登記・実測などの注釈を除去）
                                    # パターン: 97.5m2（登記） → 97.5m²
                                    # または: 118.58m2 → 118.58m²
                                    match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)', value)
                                    if match:
                                        num = match.group(1)
                                        if 'm²' in value or 'm2' in value or '㎡' in value:
                                            return f"{num}m²"
                                        elif '坪' in value:
                                            return f"{num}坪"
                                    # 数値が見つからない場合は元の値を返す
                                    return value

            # 方法3: dl/dt/dd形式
            dls = soup.find_all('dl')
            for dl in dls:
                dts = dl.find_all('dt')
                dds = dl.find_all('dd')
                for dt, dd in zip(dts, dds):
                    dt_text = dt.get_text(strip=True)
                    if any(keyword in dt_text for keyword in keywords):
                        value = dd.get_text(strip=True)
                        if value and value != '-':
                            # 数値部分を抽出
                            match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)', value)
                            if match:
                                num = match.group(1)
                                if 'm²' in value or 'm2' in value or '㎡' in value:
                                    return f"{num}m²"
                                elif '坪' in value:
                                    return f"{num}坪"
                            return value

            # 方法4: キーワードを含む要素の次の兄弟要素から数値を探す
            for keyword in keywords:
                # キーワードを含むすべての要素を探す
                keyword_elements = soup.find_all(string=lambda text: text and keyword in text)
                for elem in keyword_elements:
                    parent = elem.parent
                    if parent:
                        # 親要素の次の兄弟要素を確認
                        next_sibling = parent.find_next_sibling()
                        if next_sibling:
                            sibling_text = next_sibling.get_text(strip=True)
                            # 数値パターンを探す
                            match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)', sibling_text)
                            if match:
                                num = match.group(1)
                                if 'm²' in sibling_text or 'm2' in sibling_text or '㎡' in sibling_text:
                                    return f"{num}m²"
                                elif '坪' in sibling_text:
                                    return f"{num}坪"

                        # 親要素内の次のテキストノードを確認
                        next_text = parent.find_next(string=True)
                        if next_text:
                            next_text_str = str(next_text).strip()
                            match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)', next_text_str)
                            if match:
                                num = match.group(1)
                                if 'm²' in next_text_str or 'm2' in next_text_str or '㎡' in next_text_str:
                                    return f"{num}m²"
                                elif '坪' in next_text_str:
                                    return f"{num}坪"

        except Exception as e:
            print(f"    ✗ {area_type}抽出エラー: {e}")

        return None

    def extract_layout(self, soup):
        """間取りを抽出"""
        try:
            # パターン1: 間取りヒント
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if '間取り' in th_text:
                            td = row.find('td')
                            if td:
                                return td.get_text(strip=True)

            # パターン2: 正規表現で間取りパターンを探す
            page_text = soup.get_text()
            layout_pattern = r'(\d+[SLDK]+(?:\+[SLDK]+)?)'
            match = re.search(layout_pattern, page_text)
            if match:
                return match.group(1)

        except:
            pass
        return None

    def extract_age(self, soup):
        """築年月を抽出"""
        try:
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if '築年月' in th_text or '完成時期' in th_text:
                            td = row.find('td')
                            if td:
                                return td.get_text(strip=True)
        except:
            pass
        return None

    def extract_land_rights(self, soup):
        """土地権利を抽出"""
        try:
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        if '土地の権利' in th_text or '土地権利' in th_text:
                            td = row.find('td')
                            if td:
                                return td.get_text(strip=True)
        except:
            pass
        return None

    def extract_ratio(self, soup, ratio_type):
        """建蔽率・容積率を抽出"""
        try:
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th and ratio_type in th.get_text():
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)
        except:
            pass
        return None

    def has_next_page(self, soup):
        """次のページが存在するか確認"""
        try:
            next_link = soup.find('a', rel='next') or \
                       soup.find('a', string='次へ') or \
                       soup.find('a', class_='pagination-next')
            return next_link is not None
        except:
            return False

    def scrape(self, max_pages=10):
        """スクレイピング実行"""
        print(f"エリア「{self.area_keyword}」の物件情報を取得開始...")

        page = 1
        while page <= max_pages:
            print(f"\n{'='*60}")
            print(f"--- {page}ページ目を処理中 ---")
            print(f"{'='*60}")

            search_url = self.build_search_url(page)
            print(f"URL: {search_url}")

            soup = self.get_property_list_page(search_url)
            if not soup:
                break

            # ページタイトル確認
            title = soup.find('title')

            if title and 'エラー' in title.get_text():
                print("❌ エラーページに到達しました。処理を終了します。")
                break

            # 物件リンクを取得
            property_links = self.extract_property_links(soup)
            print(f"\n✓ {len(property_links)}件の物件を発見")

            if len(property_links) == 0:
                print("⚠️ 物件が見つかりませんでした。最終ページの可能性があります。")
                break

            # 各物件の詳細を取得
            for idx, link in enumerate(property_links, 1):
                print(f"\n  [{idx}/{len(property_links)}] 取得中...")
                property_data = self.extract_property_details(link)
                if property_data:
                    self.properties.append(property_data)
                    print(f"    ✓ 完了")
                    # 価格を見やすく表示（カンマ区切り）
                    price = property_data.get('販売価格')
                    if price:
                        print(f"      価格: {price:,}円")
                    else:
                        print(f"      価格: N/A")
                    print(f"      交通: {property_data.get('沿線・駅', 'N/A')}")
                    print(f"      土地: {property_data.get('土地面積', 'N/A')}")
                    print(f"      建物: {property_data.get('建物面積', 'N/A')}")
                else:
                    print(f"    ✗ データ取得失敗")

            # 次ページの確認
            if not self.has_next_page(soup):
                print("\n最終ページに到達しました")
                break

            page += 1
            print(f"\n次のページまで待機中...")
            time.sleep(random.uniform(2.0, 4.0))

        print(f"\n{'='*60}")
        print(f"✓ 合計 {len(self.properties)} 件の物件情報を取得しました")
        print(f"{'='*60}")

    def extract_area_number(self, area_text):
        """
        面積テキストから数値を抽出
        入力例: 74.57m² または 74.57m2（実測）
        出力例: 74.57
        """
        if not area_text:
            return None

        try:
            # 数値部分を抽出
            match = re.search(r'(\d+\.?\d*)', str(area_text))
            if match:
                return float(match.group(1))
        except:
            pass

        return None

    def convert_m2_to_tsubo(self, area_m2):
        """
        m²を坪に変換
        1坪 = 3.30579 m²
        """
        if not area_m2 or area_m2 <= 0:
            return None

        try:
            tsubo = area_m2 / 3.30579
            return round(tsubo, 2)  # 小数点第2位まで
        except:
            return None

    def calculate_unit_price(self, price, land_area_tsubo):
        """
        坪単価を計算
        """
        if not price or not land_area_tsubo or land_area_tsubo <= 0:
            return None

        try:
            unit_price = price / land_area_tsubo
            return int(unit_price)
        except:
            return None

    def extract_building_age_years(self, age_text):
        """
        築年月から築年数を抽出
        入力例: 2001年2月 または 築24年
        出力例: 24
        """
        if not age_text:
            return None

        try:
            # パターン1: 「築○年」形式
            match = re.search(r'築(\d+)年', age_text)
            if match:
                return int(match.group(1))

            # パターン2: 「YYYY年MM月」形式
            match = re.search(r'(\d{4})年', age_text)
            if match:
                built_year = int(match.group(1))
                current_year = datetime.now().year
                age = current_year - built_year
                return age if age >= 0 else None

        except:
            pass

        return None

    def estimate_building_price(self, building_area_m2, building_age_years, structure_type='木造'):
        """
        建物価格を推定（減価償却を考慮）

        :param building_area_m2: 建物面積（m²）
        :param building_age_years: 築年数
        :param structure_type: 構造（木造/鉄骨造/RC造）
        :return: 推定建物価格（円）
        """
        # NaNチェックを追加
        if pd.isna(building_area_m2) or not building_area_m2 or building_area_m2 <= 0:
            return None

        # 新築時の建物単価（坪あたり）を設定
        # 構造別の標準的な建築単価
        unit_prices = {
            '木造': 600000,  # 60万円/坪
            '鉄骨造': 800000,  # 80万円/坪
            'RC造': 1000000,  # 100万円/坪
            '軽量鉄骨': 700000,  # 70万円/坪
        }

        # 法定耐用年数
        useful_life = {
            '木造': 22,
            '鉄骨造': 34,
            'RC造': 47,
            '軽量鉄骨': 27,
        }

        # デフォルトは木造として計算
        unit_price_per_tsubo = unit_prices.get(structure_type, unit_prices['木造'])
        life_years = useful_life.get(structure_type, useful_life['木造'])

        # 建物面積を坪に変換
        building_area_tsubo = building_area_m2 / 3.30579

        # 新築時の建物価格
        new_building_price = building_area_tsubo * unit_price_per_tsubo

        # 築年数がない場合またはNaNの場合は新築価格を返す
        if pd.isna(building_age_years) or not building_age_years or building_age_years < 0:
            return int(new_building_price)

        # 減価償却の計算（定額法）
        # 残存価値 = 新築価格 × (1 - 築年数 / 耐用年数)
        # ただし、最低10%は残存価値として残す
        if building_age_years >= life_years:
            # 耐用年数を超えている場合は10%の残存価値
            depreciated_price = new_building_price * 0.1
        else:
            # 定額法による減価償却
            depreciation_rate = building_age_years / life_years
            remaining_rate = 1 - depreciation_rate
            # 最低10%は保証
            remaining_rate = max(remaining_rate, 0.1)
            depreciated_price = new_building_price * remaining_rate

        return int(depreciated_price)

    def calculate_land_unit_price(self, total_price, estimated_building_price, land_area_tsubo):
        """
        土地の坪単価を計算（建物価格を除外）

        :param total_price: 販売価格（円）
        :param estimated_building_price: 推定建物価格（円）
        :param land_area_tsubo: 土地面積（坪）
        :return: 土地坪単価（円/坪）
        """
        # NaNチェックを追加
        if pd.isna(total_price) or not total_price or pd.isna(
                land_area_tsubo) or not land_area_tsubo or land_area_tsubo <= 0:
            return None

        # 建物価格を差し引いて土地価格を算出
        if estimated_building_price and not pd.isna(estimated_building_price):
            land_price = total_price - estimated_building_price
            # 土地価格がマイナスにならないように調整
            land_price = max(land_price, total_price * 0.3)  # 最低でも総額の30%は土地価格
        else:
            # 建物価格が推定できない場合は総額の70%を土地価格と仮定
            land_price = total_price * 0.7

        # 土地坪単価を計算
        land_unit_price = land_price / land_area_tsubo

        return int(land_unit_price)

    def extract_road_info(self, soup):
        """
        私道負担・道路情報を抽出して分割

        入力例: 無、南東6ｍ幅
        出力例: ('無', '南東6ｍ幅')

        入力例: 2.61m2、東2.7ｍ幅（接道幅2.2ｍ）
        出力例: ('2.61m2', '東2.7ｍ幅（接道幅2.2ｍ）')
        """
        try:
            # 方法1: table形式
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    th = row.find('th')
                    if th:
                        th_text = th.get_text(strip=True)
                        # 「私道負担・道路」「私道負担」「道路」などのキーワードを探す
                        if '私道負担' in th_text and '道路' in th_text:
                            td = row.find('td')
                            if td:
                                value = td.get_text(strip=True)
                                if value and value != '-':
                                    # 「、」で分割
                                    return self.split_road_info(value)

            # 方法2: dl/dt/dd形式
            dls = soup.find_all('dl')
            for dl in dls:
                dts = dl.find_all('dt')
                dds = dl.find_all('dd')
                for dt, dd in zip(dts, dds):
                    dt_text = dt.get_text(strip=True)
                    if '私道負担' in dt_text and '道路' in dt_text:
                        value = dd.get_text(strip=True)
                        if value and value != '-':
                            return self.split_road_info(value)

        except Exception as e:
            print(f"    ✗ 私道負担・道路抽出エラー: {e}")

        return (None, None)

    def split_road_info(self, road_info_text):
        """
        私道負担・道路のテキストを分割

        パターン1: 無、南東6ｍ幅
        パターン2: 2.61m2、東2.7ｍ幅（接道幅2.2ｍ）
        パターン3: 無、南東4.2ｍ幅（接道幅5.7ｍ）
        """
        try:
            # 「、」で分割
            if '、' in road_info_text:
                parts = road_info_text.split('、', 1)  # 最初の「、」で分割
                shido_burden = parts[0].strip()
                road = parts[1].strip() if len(parts) > 1 else None
                return (shido_burden, road)

            # 「、」がない場合は全体を道路情報として扱う
            return (None, road_info_text.strip())

        except Exception as e:
            print(f"    ✗ 私道負担・道路分割エラー: {e}")
            return (None, None)

    def classify_walk_time(self, station_info):
        """
        沿線・駅情報から徒歩分数を抽出して分類

        入力例1: 学芸大学 徒歩15分
        出力例1: 15分以内

        入力例2: 溝の口 バス24分初山 徒歩7分
        出力例2: 10分以内

        入力例3: 学芸大学 徒歩15分 / 三軒茶屋 徒歩18分
        出力例3: 15分以内（最短の駅を基準）
        """
        if not station_info:
            return None

        try:
            # 徒歩○分のパターンを全て抽出
            walk_pattern = r'徒歩\s*(\d+)分'
            walk_times = re.findall(walk_pattern, station_info)

            if not walk_times:
                return None

            # 数値に変換して最小値を取得（複数駅がある場合は最短を採用）
            walk_minutes = [int(t) for t in walk_times]
            min_walk_time = min(walk_minutes)

            # 分類
            if min_walk_time <= 5:
                return '5分以内'
            elif min_walk_time <= 10:
                return '10分以内'
            elif min_walk_time <= 15:
                return '15分以内'
            elif min_walk_time <= 20:
                return '20分以内'
            elif min_walk_time <= 25:
                return '25分以内'
            elif min_walk_time <= 30:
                return '30分以内'
            else:
                return 'その他'

        except Exception as e:
            print(f"    ✗ 徒歩分数分類エラー: {e}")
            return None

    def save_to_csv(self):
        """CSVファイルに保存"""
        if not self.properties:
            print("保存するデータがありません")
            return

        df = pd.DataFrame(self.properties)

        # 土地面積（m²）から数値を抽出
        df['土地面積_m2'] = df['土地面積'].apply(self.extract_area_number)

        # m²を坪に変換
        df['土地面積（坪）'] = df['土地面積_m2'].apply(self.convert_m2_to_tsubo)

        # 建物面積も坪に変換
        df['建物面積_m2'] = df['建物面積'].apply(self.extract_area_number)
        df['建物面積（坪）'] = df['建物面積_m2'].apply(self.convert_m2_to_tsubo)

        # 築年数を抽出
        df['築年数'] = df['築年月'].apply(self.extract_building_age_years)

        # 建物価格を推定（NaN対応）
        df['推定建物価格'] = df.apply(
            lambda row: self.estimate_building_price(
                row['建物面積_m2'],
                row['築年数'],
                '木造'
            ) if pd.notna(row['建物面積_m2']) else None,
            axis=1
        )

        # 推定土地価格を計算（NaN対応）
        df['推定土地価格'] = df.apply(
            lambda row: (row['販売価格'] - row['推定建物価格'])
            if pd.notna(row['販売価格']) and pd.notna(row['推定建物価格'])
            else None,
            axis=1
        )

        # 土地坪単価を計算（建物価格を除外、NaN対応）
        df['土地坪単価（円/坪）'] = df.apply(
            lambda row: self.calculate_land_unit_price(
                row['販売価格'],
                row['推定建物価格'],
                row['土地面積（坪）']
            ) if pd.notna(row['販売価格']) and pd.notna(row['土地面積（坪）']) else None,
            axis=1
        )

        # 参考：従来の坪単価（建物込み）も残す
        df['参考_総額坪単価（円/坪）'] = df.apply(
            lambda row: self.calculate_unit_price(row['販売価格'], row['土地面積（坪）'])
            if pd.notna(row['販売価格']) and pd.notna(row['土地面積（坪）']) else None,
            axis=1
        )

        # 徒歩分数を分類（追加）
        df['徒歩分数'] = df['沿線・駅'].apply(self.classify_walk_time)

        # 重複データの除外
        print(f"\n重複チェック前: {len(df)}件")

        duplicate_columns = ['販売価格', '土地面積（坪）', '建物面積', '築年月', '所在地']

        df_deduplicated = df.drop_duplicates(subset=duplicate_columns, keep='first')

        removed_count = len(df) - len(df_deduplicated)
        print(f"重複除外: {removed_count}件")
        print(f"重複チェック後: {len(df_deduplicated)}件")

        if removed_count > 0:
            print(f"\n除外された重複物件:")
            duplicates = df[df.duplicated(subset=duplicate_columns, keep='first')]
            for idx, row in duplicates.iterrows():
                price = f"{row['販売価格']:,.0f}円" if pd.notna(row['販売価格']) else 'N/A'
                land_area = f"{row['土地面積（坪）']:.2f}坪" if pd.notna(row['土地面積（坪）']) else 'N/A'
                building_area = row['建物面積'] if pd.notna(row['建物面積']) else 'N/A'
                age = row['築年月'] if pd.notna(row['築年月']) else 'N/A'
                print(
                    f"  - {row['物件名']} | 価格:{price} | 土地:{land_area} | 建物:{building_area} | 築:{age} | {row['所在地']}")

        df = df_deduplicated

        # カラムの順序を調整（徒歩分数を追加）
        columns_order = [
            'snapshot_date',
            '物件名',
            '販売価格',
            '推定建物価格',
            '推定土地価格',
            '土地面積',
            '土地面積（坪）',
            '土地坪単価（円/坪）',
            '参考_総額坪単価（円/坪）',
            '建物面積',
            '建物面積（坪）',
            '間取り',
            '築年月',
            '築年数',
            '所在地',
            '沿線・駅',
            '徒歩分数',  # 追加
            'バスフラグ',
            '土地権利',
            '私道負担',
            '道路',
            '物件詳細URL'
        ]

        # 存在するカラムのみ並び替え（作業用カラムは除外）
        existing_columns = [col for col in columns_order if col in df.columns]

        # 作業用カラムを削除
        df = df[existing_columns]

        # ファイル名にスナップショット日付を追加
        snapshot_date = datetime.now().strftime('%Y%m%d')
        filename = f"{snapshot_date}_result_{self.area_keyword.replace(' ', '_')}.csv"

        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"\n✓ {filename} に保存しました")

        print(f"\n取得データのサマリー:")
        print(f"  総件数: {len(df)}")
        print(f"  データ取得日: {df['snapshot_date'].iloc[0] if len(df) > 0 else 'N/A'}")
        print(f"  カラム: {', '.join(df.columns)}")

        # データの充足率を表示
        for col in df.columns:
            non_null = df[col].notna().sum()
            rate = (non_null / len(df)) * 100
            print(f"  {col}: {non_null}件 ({rate:.1f}%)")

        # 価格の統計情報
        if '販売価格' in df.columns and df['販売価格'].notna().sum() > 0:
            print(f"\n販売価格統計:")
            print(f"  最小: {df['販売価格'].min():,.0f}円")
            print(f"  最大: {df['販売価格'].max():,.0f}円")
            print(f"  平均: {df['販売価格'].mean():,.0f}円")
            print(f"  中央値: {df['販売価格'].median():,.0f}円")

        # 推定建物価格の統計
        if '推定建物価格' in df.columns and df['推定建物価格'].notna().sum() > 0:
            print(f"\n推定建物価格統計:")
            print(f"  最小: {df['推定建物価格'].min():,.0f}円")
            print(f"  最大: {df['推定建物価格'].max():,.0f}円")
            print(f"  平均: {df['推定建物価格'].mean():,.0f}円")
            print(f"  中央値: {df['推定建物価格'].median():,.0f}円")

        # 推定土地価格の統計
        if '推定土地価格' in df.columns and df['推定土地価格'].notna().sum() > 0:
            print(f"\n推定土地価格統計:")
            print(f"  最小: {df['推定土地価格'].min():,.0f}円")
            print(f"  最大: {df['推定土地価格'].max():,.0f}円")
            print(f"  平均: {df['推定土地価格'].mean():,.0f}円")
            print(f"  中央値: {df['推定土地価格'].median():,.0f}円")

        # 土地面積の統計情報
        if '土地面積（坪）' in df.columns and df['土地面積（坪）'].notna().sum() > 0:
            print(f"\n土地面積統計:")
            print(f"  最小: {df['土地面積（坪）'].min():.2f}坪")
            print(f"  最大: {df['土地面積（坪）'].max():.2f}坪")
            print(f"  平均: {df['土地面積（坪）'].mean():.2f}坪")
            print(f"  中央値: {df['土地面積（坪）'].median():.2f}坪")

        # 土地坪単価の統計情報
        if '土地坪単価（円/坪）' in df.columns and df['土地坪単価（円/坪）'].notna().sum() > 0:
            print(f"\n土地坪単価統計（建物価格除外後）:")
            print(f"  最小: {df['土地坪単価（円/坪）'].min():,.0f}円/坪")
            print(f"  最大: {df['土地坪単価（円/坪）'].max():,.0f}円/坪")
            print(f"  平均: {df['土地坪単価（円/坪）'].mean():,.0f}円/坪")
            print(f"  中央値: {df['土地坪単価（円/坪）'].median():,.0f}円/坪")

        # 参考：総額坪単価の統計
        if '参考_総額坪単価（円/坪）' in df.columns and df['参考_総額坪単価（円/坪）'].notna().sum() > 0:
            print(f"\n参考_総額坪単価統計（建物価格込み）:")
            print(f"  最小: {df['参考_総額坪単価（円/坪）'].min():,.0f}円/坪")
            print(f"  最大: {df['参考_総額坪単価（円/坪）'].max():,.0f}円/坪")
            print(f"  平均: {df['参考_総額坪単価（円/坪）'].mean():,.0f}円/坪")
            print(f"  中央値: {df['参考_総額坪単価（円/坪）'].median():,.0f}円/坪")

        # 徒歩分数の分布（追加）
        if '徒歩分数' in df.columns and df['徒歩分数'].notna().sum() > 0:
            print(f"\n徒歩分数の分布:")
            walk_time_counts = df['徒歩分数'].value_counts().sort_index()
            for category, count in walk_time_counts.items():
                rate = (count / len(df)) * 100
                print(f"  {category}: {count}件 ({rate:.1f}%)")



# 実行例
if __name__ == "__main__":
    # area_keywordを指定するだけでOK
    scraper = SuumoScraper(area_keyword="世田谷区下馬")

    # 生成されたURLを確認（オプション）
    print(f"検索URL: {scraper.search_url}")

    scraper.scrape(max_pages=5)
    scraper.save_to_csv()