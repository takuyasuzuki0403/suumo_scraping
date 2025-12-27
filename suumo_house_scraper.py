import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
from urllib.parse import urljoin, quote
import warnings
import re
from datetime import datetime
import os

warnings.filterwarnings('ignore', category=DeprecationWarning)

class SuumoScraper:
    def __init__(self, area_keyword, land_master_path='analysis_land/data/master_data_land.csv'):
        self.area_keyword = area_keyword
        self.base_url = "https://suumo.jp"
        self.search_url = self.generate_search_url(area_keyword)
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0'
        ]
        self.properties = []
        self.land_master_df = self.load_land_master_data(land_master_path)

    def load_land_master_data(self, filepath):
        """土地マスターデータを読み込む"""
        try:
            if not os.path.exists(filepath):
                print(f"⚠️ 土地マスターデータが見つかりません: {filepath}")
                return None

            df = pd.read_csv(filepath, encoding='utf-8-sig')
            required_cols = ['Area', 'City', '坪単価（円/坪）', '売却済']

            if not all(col in df.columns for col in required_cols):
                print(f"⚠️ 必要なカラムがありません")
                return None

            df_active = df[df['売却済'] == 'N'].copy()
            df_active['Prefecture'] = df_active['所在地'].apply(self.extract_prefecture)

            area_stats = df_active.groupby('Area')['坪単価（円/坪）'].agg(['median', 'count']).reset_index()
            area_stats.columns = ['Area', 'median_unit_price', 'count']

            city_stats = df_active.groupby('City')['坪単価（円/坪）'].agg(['median', 'count']).reset_index()
            city_stats.columns = ['City', 'median_unit_price', 'count']

            pref_stats = df_active.groupby('Prefecture')['坪単価（円/坪）'].agg(['median', 'count']).reset_index()
            pref_stats.columns = ['Prefecture', 'median_unit_price', 'count']

            print(f"✓ 土地マスターデータ読込: Area{len(area_stats)}件, City{len(city_stats)}件, Pref{len(pref_stats)}件")

            return {'area': area_stats, 'city': city_stats, 'prefecture': pref_stats}

        except Exception as e:
            print(f"⚠️ 土地マスターデータ読込エラー: {e}")
            return None

    def extract_prefecture(self, address):
        """住所から都道府県を抽出"""
        if not address or pd.isna(address):
            return None

        prefectures = [
            '北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
            '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
            '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
            '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
            '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
            '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
            '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県'
        ]

        for pref in prefectures:
            if address.startswith(pref):
                return pref
        return None

    def parse_address_for_matching(self, address):
        """マッチング用にCityとAreaを抽出"""
        if not address or pd.isna(address):
            return None, None

        address_without_pref = address
        for pref in ['北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                     '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                     '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
                     '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
                     '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                     '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
                     '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県']:
            if address.startswith(pref):
                address_without_pref = address[len(pref):]
                break

        # 市区を抽出
        for pattern in [r'([^市]+市[^区]+区)', r'([^区]+区)', r'([^市]+市)']:
            match = re.match(pattern, address_without_pref)
            if match:
                city = match.group(1)
                area_match = re.match(pattern.replace(')', r'[^０-９0-9]+)'), address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

        return None, None

    def get_land_unit_price_from_master(self, address):
        """土地マスターデータから坪単価を取得"""
        if self.land_master_df is None or not address:
            return None, None

        city, area = self.parse_address_for_matching(address)
        prefecture = self.extract_prefecture(address)

        # Area完全一致
        if area:
            area_match = self.land_master_df['area'][self.land_master_df['area']['Area'] == area]
            if len(area_match) > 0:
                unit_price = area_match.iloc[0]['median_unit_price']
                count = area_match.iloc[0]['count']
                if pd.notna(unit_price):
                    return unit_price, f'Area一致({count}件)'

        # City一致
        if city:
            city_match = self.land_master_df['city'][self.land_master_df['city']['City'] == city]
            if len(city_match) > 0:
                unit_price = city_match.iloc[0]['median_unit_price']
                count = city_match.iloc[0]['count']
                if pd.notna(unit_price):
                    return unit_price, f'City一致({count}件)'

        # Prefecture一致
        if prefecture:
            pref_match = self.land_master_df['prefecture'][self.land_master_df['prefecture']['Prefecture'] == prefecture]
            if len(pref_match) > 0:
                unit_price = pref_match.iloc[0]['median_unit_price']
                count = pref_match.iloc[0]['count']
                if pd.notna(unit_price):
                    return unit_price, f'都道府県一致({count}件)'

        return None, 'マッチなし'

    def generate_search_url(self, area_keyword):
        """検索URLを生成"""
        encoded_keyword = quote(area_keyword)
        return f"https://suumo.jp/jj/bukken/ichiran/JJ010FJ001/?ar=030&bs=021&fw={encoded_keyword}"

    def get_headers(self):
        """ランダムなUser-Agentを返す"""
        return {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
        }

    def build_search_url(self, page=1):
        """検索URLを構築"""
        if page > 1:
            separator = '&' if '?' in self.search_url else '?'
            return f"{self.search_url}{separator}page={page}"
        return self.search_url

    def get_property_list_page(self, url):
        """物件一覧ページを取得"""
        try:
            response = requests.get(url, headers=self.get_headers(), timeout=10)
            response.encoding = response.apparent_encoding
            if response.status_code == 200:
                return BeautifulSoup(response.content, 'html.parser')
            print(f"ページ取得エラー: {response.status_code}")
        except Exception as e:
            print(f"リクエストエラー: {e}")
        return None

    def extract_property_links(self, soup):
        """物件詳細ページのリンクを抽出"""
        links = []
        try:
            property_units = soup.find_all('div', class_='property_unit')
            for unit in property_units:
                link_tag = unit.find('a', href=True)
                if link_tag:
                    href = link_tag.get('href', '')
                    if href and not href.startswith(('#', 'javascript')):
                        detail_url = urljoin(self.base_url, href)
                        if detail_url not in links:
                            links.append(detail_url)

            if not links:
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
            print(f"リンク抽出エラー: {e}")

        return links

    def extract_property_details(self, url):
        """物件詳細ページから情報を抽出"""
        try:
            time.sleep(random.uniform(1.5, 3.0))
            soup = self.get_property_list_page(url)
            if not soup:
                return None

            address = self.extract_address(soup)
            property_name = self.generate_property_name(address)
            shido_burden, road = self.extract_road_info(soup)
            station_info, bus_flag = self.extract_station(soup)

            return {
                'snapshot_date': datetime.now().strftime('%Y-%m-%d'),
                '物件名': property_name,
                '販売価格': self.extract_price(soup),
                '所在地': address,
                '沿線・駅': station_info,
                'バスフラグ': bus_flag,
                '土地面積': self.extract_area(soup, '土地面積'),
                '建物面積': self.extract_area(soup, '建物面積'),
                '間取り': self.extract_layout(soup),
                '築年月': self.extract_age(soup),
                '土地権利': self.extract_land_rights(soup),
                '私道負担': shido_burden,
                '道路': road,
                '物件詳細URL': url
            }
        except Exception as e:
            print(f"詳細抽出エラー ({url}): {e}")
            return None

    def generate_property_name(self, address):
        """所在地から物件名を生成"""
        if not address:
            return None

        prefectures = ['北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                      '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                      '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
                      '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
                      '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                      '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
                      '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県']

        for prefecture in prefectures:
            if address.startswith(prefecture):
                return address[len(prefecture):].strip()
        return address

    def convert_price_to_number(self, price_text):
        """価格テキストを数値に変換"""
        try:
            price_text = re.sub(r'\[.*?\]', '', price_text).replace('円', '').replace(',', '').strip()
            total = 0

            if '億' in price_text:
                match = re.search(r'(\d+(?:\.\d+)?)億', price_text)
                if match:
                    total += float(match.group(1)) * 100000000
                    price_text = price_text.replace(match.group(0), '')

            if '万' in price_text:
                match = re.search(r'(\d+(?:\.\d+)?)万', price_text)
                if match:
                    total += float(match.group(1)) * 10000
                    price_text = price_text.replace(match.group(0), '')

            remaining = re.sub(r'[^\d.]', '', price_text)
            if remaining:
                total += float(remaining)

            return int(total)
        except Exception as e:
            print(f"価格変換エラー ({price_text}): {e}")
            return None

    def extract_price(self, soup):
        """価格を抽出"""
        try:
            price_elem = soup.find('span', class_='price') or \
                        soup.find('div', class_='price') or \
                        soup.find('dd', class_='property_view_note-list--value_price')

            if price_elem:
                return self.convert_price_to_number(price_elem.get_text(strip=True))

            tables = soup.find_all('table')
            for table in tables:
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and ('価格' in th.get_text(strip=True) or '販売価格' in th.get_text(strip=True)):
                        td = row.find('td')
                        if td:
                            return self.convert_price_to_number(td.get_text(strip=True))
        except Exception as e:
            print(f"価格抽出エラー: {e}")
        return None

    def extract_address(self, soup):
        """住所を抽出"""
        try:
            tables = soup.find_all('table')
            for table in tables:
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and '所在地' in th.get_text():
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)

            dls = soup.find_all('dl')
            for dl in dls:
                dt = dl.find('dt')
                if dt and '所在地' in dt.get_text():
                    dd = dl.find('dd')
                    if dd:
                        return dd.get_text(strip=True)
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
        """面積を抽出"""
        keywords = ['建物面積'] if area_type == '建物面積' else ['土地面積', '敷地面積']

        try:
            # タグから検索
            for tag_name in ['span', 'p', 'div']:
                for elem in soup.find_all(tag_name):
                    text = elem.get_text(strip=True)
                    for keyword in keywords:
                        if keyword in text:
                            match = re.search(rf'{keyword}\s*(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)', text)
                            if match:
                                value = match.group(1)
                                if 'm²' in text or 'm2' in text or '㎡' in text:
                                    return f"{value}m²"
                                elif '坪' in text:
                                    return f"{value}坪"

            # テーブルから検索
            for table in soup.find_all('table'):
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and any(kw in th.get_text(strip=True) for kw in keywords):
                        td = row.find('td')
                        if td:
                            value = td.get_text(strip=True)
                            if value and value != '-':
                                match = re.search(r'(\d+\.?\d*)\s*(?:m²|m2|㎡|坪)', value)
                                if match:
                                    num = match.group(1)
                                    if 'm²' in value or 'm2' in value or '㎡' in value:
                                        return f"{num}m²"
                                    elif '坪' in value:
                                        return f"{num}坪"
                                return value
        except Exception as e:
            print(f"{area_type}抽出エラー: {e}")
        return None

    def extract_layout(self, soup):
        """間取りを抽出"""
        try:
            for table in soup.find_all('table'):
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and '間取り' in th.get_text(strip=True):
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)
        except:
            pass
        return None

    def extract_age(self, soup):
        """築年月を抽出"""
        try:
            for table in soup.find_all('table'):
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and ('築年月' in th.get_text(strip=True) or '完成時期' in th.get_text(strip=True)):
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)
        except:
            pass
        return None

    def extract_land_rights(self, soup):
        """土地権利を抽出"""
        try:
            for table in soup.find_all('table'):
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and ('土地の権利' in th.get_text(strip=True) or '土地権利' in th.get_text(strip=True)):
                        td = row.find('td')
                        if td:
                            return td.get_text(strip=True)
        except:
            pass
        return None

    def extract_road_info(self, soup):
        """私道負担・道路情報を抽出"""
        try:
            for table in soup.find_all('table'):
                for row in table.find_all('tr'):
                    th = row.find('th')
                    if th and '私道負担' in th.get_text(strip=True) and '道路' in th.get_text(strip=True):
                        td = row.find('td')
                        if td:
                            value = td.get_text(strip=True)
                            if value and value != '-':
                                if '、' in value:
                                    parts = value.split('、', 1)
                                    return (parts[0].strip(), parts[1].strip() if len(parts) > 1 else None)
                                return (None, value.strip())
        except Exception as e:
            print(f"私道負担・道路抽出エラー: {e}")
        return (None, None)

    def classify_walk_time(self, station_info):
        """徒歩分数を分類"""
        if not station_info:
            return None

        try:
            walk_times = re.findall(r'徒歩\s*(\d+)分', station_info)
            if not walk_times:
                return None

            min_walk_time = min(int(t) for t in walk_times)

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
        except:
            return None

    def has_next_page(self, soup):
        """次のページが存在するか確認"""
        try:
            return soup.find('a', rel='next') or soup.find('a', string='次へ') or soup.find('a', class_='pagination-next')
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
            soup = self.get_property_list_page(search_url)
            if not soup:
                break

            title = soup.find('title')
            if title and 'エラー' in title.get_text():
                print("❌ エラーページに到達")
                break

            property_links = self.extract_property_links(soup)
            print(f"✓ {len(property_links)}件の物件を発見")

            if len(property_links) == 0:
                print("⚠️ 物件が見つかりませんでした")
                break

            for idx, link in enumerate(property_links, 1):
                print(f"  [{idx}/{len(property_links)}] 取得中...")
                property_data = self.extract_property_details(link)
                if property_data:
                    self.properties.append(property_data)
                    print(f"    ✓ 完了")
                else:
                    print(f"    ✗ 失敗")

            if not self.has_next_page(soup):
                print("\n最終ページに到達")
                break

            page += 1
            time.sleep(random.uniform(2.0, 4.0))

        print(f"\n✓ 合計 {len(self.properties)} 件取得")

    def normalize_area_to_m2(self, area_text):
        """面積データを平方メートルに統一"""
        if not area_text or pd.isna(area_text):
            return None

        try:
            area_str = str(area_text).strip()

            # 坪表記をm²に変換
            match = re.search(r'([\d.]+)\s*坪', area_str)
            if match:
                tsubo_value = float(match.group(1))
                m2_value = tsubo_value * 3.30579
                print(f"    [面積補正] {area_str} → {m2_value:.2f}m²")
                return round(m2_value, 2)

            # m²表記
            match = re.search(r'([\d.]+)\s*(?:m²|m2|㎡)', area_str)
            if match:
                return float(match.group(1))

            # 数値のみ
            return float(area_str)
        except:
            return None

    def convert_m2_to_tsubo(self, area_m2):
        """m²を坪に変換"""
        if not area_m2 or area_m2 <= 0:
            return None
        try:
            return round(area_m2 / 3.30579, 2)
        except:
            return None

    def extract_building_age_years(self, age_text):
        """築年月から築年数を抽出"""
        if not age_text:
            return None

        try:
            match = re.search(r'築(\d+)年', age_text)
            if match:
                return int(match.group(1))

            match = re.search(r'(\d{4})年', age_text)
            if match:
                built_year = int(match.group(1))
                age = datetime.now().year - built_year
                return age if age >= 0 else None
        except:
            pass
        return None

    def estimate_building_price_depreciation(self, building_area_m2, building_age_years, structure_type='木造'):
        """建物価格を推定（減価償却）"""
        if pd.isna(building_area_m2) or not building_area_m2 or building_area_m2 <= 0:
            return None

        unit_prices = {'木造': 824000, '軽量鉄骨': 988800, '鉄骨造': 1154800, 'RC造': 1401680}
        useful_life = {'木造': 22, '鉄骨造': 34, 'RC造': 47, '軽量鉄骨': 27}

        unit_price_per_tsubo = unit_prices.get(structure_type, unit_prices['木造'])
        life_years = useful_life.get(structure_type, useful_life['木造'])
        building_area_tsubo = building_area_m2 / 3.30579
        new_building_price = building_area_tsubo * unit_price_per_tsubo

        if pd.isna(building_age_years) or not building_age_years or building_age_years < 0:
            return int(new_building_price)

        if building_age_years >= life_years:
            return int(new_building_price * 0.1)

        remaining_rate = max(1 - (building_age_years / life_years), 0.1)
        return int(new_building_price * remaining_rate)

    def save_to_csv(self):
        """CSVファイルに保存"""
        if not self.properties:
            print("保存するデータがありません")
            return

        df = pd.DataFrame(self.properties)

        # 面積データの正規化
        print("\n面積データの正規化中...")
        df['土地面積_m2'] = df['土地面積'].apply(self.normalize_area_to_m2)
        df['土地面積（坪）'] = df['土地面積_m2'].apply(self.convert_m2_to_tsubo)
        df['建物面積_m2'] = df['建物面積'].apply(self.normalize_area_to_m2)
        df['建物面積（坪）'] = df['建物面積_m2'].apply(self.convert_m2_to_tsubo)
        df['築年数'] = df['築年月'].apply(self.extract_building_age_years)

        # 推定建物価格（減価償却ベース）
        df['推定建物価格_減価償却'] = df.apply(
            lambda row: self.estimate_building_price_depreciation(row['建物面積_m2'], row['築年数'], '木造')
            if pd.notna(row['建物面積_m2']) else None, axis=1
        )

        # 土地坪単価マッチング
        print("\n土地坪単価のマッチング処理中...")
        land_unit_prices = []
        match_levels = []

        for idx, row in df.iterrows():
            unit_price, match_level = self.get_land_unit_price_from_master(row['所在地'])
            land_unit_prices.append(unit_price)
            match_levels.append(match_level)

        df['土地坪単価（円/坪）'] = land_unit_prices
        df['坪単価マッチレベル'] = match_levels

        print("\n坪単価マッチング結果:")
        for level, count in df['坪単価マッチレベル'].value_counts().items():
            print(f"  {level}: {count}件")

        # 推定土地価格・建物価格
        df['推定土地価格'] = df.apply(
            lambda row: int(row['土地坪単価（円/坪）'] * row['土地面積（坪）'])
            if pd.notna(row['土地坪単価（円/坪）']) and pd.notna(row['土地面積（坪）']) else None, axis=1
        )

        df['推定建物価格'] = df.apply(
            lambda row: int(row['販売価格'] - row['推定土地価格'])
            if pd.notna(row['販売価格']) and pd.notna(row['推定土地価格']) else None, axis=1
        )

        df['建物価格差分'] = df.apply(
            lambda row: int(row['推定建物価格_減価償却'] - row['推定建物価格'])
            if pd.notna(row['推定建物価格_減価償却']) and pd.notna(row['推定建物価格']) else None, axis=1
        )

        df['土地値比率'] = df.apply(
            lambda row: round((row['推定土地価格'] / row['販売価格']) * 100, 1)
            if pd.notna(row['推定土地価格']) and pd.notna(row['販売価格']) and row['販売価格'] > 0 else None, axis=1
        )

        df['徒歩分数'] = df['沿線・駅'].apply(self.classify_walk_time)

        # 重複除外
        print(f"\n重複チェック前: {len(df)}件")
        df = df.drop_duplicates(subset=['販売価格', '土地面積（坪）', '建物面積_m2', '築年月', '所在地'], keep='first')
        print(f"重複チェック後: {len(df)}件")

        # カラム順序
        columns_order = [
            'snapshot_date', '物件名', '販売価格', '推定土地価格', '土地値比率',
            '推定建物価格', '推定建物価格_減価償却', '建物価格差分',
            '土地面積_m2', '土地面積（坪）', '土地坪単価（円/坪）', '坪単価マッチレベル',
            '建物面積_m2', '建物面積（坪）', '間取り', '築年月', '築年数',
            '所在地', '沿線・駅', '徒歩分数', 'バスフラグ',
            '土地権利', '私道負担', '道路', '物件詳細URL'
        ]

        df = df[[col for col in columns_order if col in df.columns]]

        # 保存
        output_dir = 'output'
        os.makedirs(output_dir, exist_ok=True)

        snapshot_date = datetime.now().strftime('%Y%m%d')
        filename = f"{snapshot_date}_result_{self.area_keyword.replace(' ', '_')}.csv"
        filepath = os.path.join(output_dir, filename)

        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        print(f"\n✓ {filepath} に保存しました")
        print(f"  総件数: {len(df)}")

''' 
# 実行例
if __name__ == "__main__":
    areas = [
        "世田谷区赤堤",
    ]

    for area in areas:
        scraper = SuumoScraper(
            area_keyword=area,
            land_master_path='analysis_land/data/master_data_land.csv'
        )
        scraper.scrape(max_pages=5)
        scraper.save_to_csv()
'''

