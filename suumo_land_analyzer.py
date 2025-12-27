import pandas as pd
import os
import glob
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime

class SuumoLandDataAnalyzer:
    def __init__(self, input_dir='Output_land', output_dir='analysis_land'):
        """
        初期化（土地情報分析用）
        :param input_dir: CSVファイルが格納されているフォルダ
        :param output_dir: 分析結果の出力先フォルダ
        """
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.df_master = None

        # 出力フォルダを作成
        self.create_output_dirs()

    def create_output_dirs(self):
        """出力フォルダを作成"""
        dirs = [
            self.output_dir,
            os.path.join(self.output_dir, 'city'),
            os.path.join(self.output_dir, 'area'),
            os.path.join(self.output_dir, 'data')
        ]

        for dir_path in dirs:
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)
                print(f"'{dir_path}' フォルダを作成しました")

    def load_and_merge_csvs(self):
        """Output_landフォルダ内の全CSVを読み込んで統合（エリア情報付き）"""
        print("\n" + "=" * 60)
        print("CSVファイルの読み込みと統合")
        print("=" * 60)

        # Output_landフォルダ内の全CSVファイルを取得
        csv_files = glob.glob(os.path.join(self.input_dir, '*.csv'))

        if not csv_files:
            print(f"エラー: '{self.input_dir}' フォルダにCSVファイルが見つかりません")
            return None

        print(f"\n{len(csv_files)}個のCSVファイルを発見:")
        for csv_file in csv_files:
            print(f"  - {os.path.basename(csv_file)}")

        # 全CSVを読み込んで結合（エリア情報を追加）
        df_list = []
        for csv_file in csv_files:
            try:
                df = pd.read_csv(csv_file, encoding='utf-8-sig')

                # ファイル名からエリア情報を抽出
                # 例: 20251226_land_世田谷区.csv → 世田谷区
                filename = os.path.basename(csv_file)
                # ファイル名のパターン: YYYYMMDD_land_エリア名.csv
                import re
                match = re.match(r'\d{8}_land_(.+)\.csv', filename)
                if match:
                    area_name = match.group(1)
                    df['_source_area'] = area_name  # エリア情報を追加
                else:
                    df['_source_area'] = 'unknown'

                df_list.append(df)
                print(f"  ✓ {os.path.basename(csv_file)}: {len(df)}件 (エリア: {df['_source_area'].iloc[0]})")
            except Exception as e:
                print(f"  ✗ {os.path.basename(csv_file)}: エラー - {e}")

        if not df_list:
            print("エラー: 読み込めるCSVファイルがありませんでした")
            return None

        # 全データを結合
        df_all = pd.concat(df_list, ignore_index=True)
        print(f"\n統合後の総件数: {len(df_all)}件")

        # エリア別の件数を表示
        area_counts = df_all['_source_area'].value_counts()
        print(f"\nエリア別データ件数:")
        for area, count in area_counts.items():
            print(f"  {area}: {count}件")

        return df_all

    def process_duplicates_and_sold(self, df):
        """重複処理と売却済判定（エリアごとに処理）"""
        print("\n" + "=" * 60)
        print("重複処理と売却済判定（エリア別）")
        print("=" * 60)

        # snapshot_dateを日付型に変換
        df['snapshot_date'] = pd.to_datetime(df['snapshot_date'])

        # 重複判定用のキー（販売価格、土地面積（坪）、所在地）
        duplicate_keys = ['販売価格', '土地面積（坪）', '所在地']

        print(f"\n重複チェック前: {len(df)}件")

        # エリアごとに処理
        processed_dfs = []

        for area in df['_source_area'].unique():
            print(f"\n--- エリア: {area} ---")
            df_area = df[df['_source_area'] == area].copy()

            print(f"  処理前: {len(df_area)}件")

            # 日付でソート（古い順）
            df_area_sorted = df_area.sort_values('snapshot_date')

            # 重複を削除（最初=最も古いものを残す）
            df_area_dedup = df_area_sorted.drop_duplicates(subset=duplicate_keys, keep='first')

            removed = len(df_area) - len(df_area_dedup)
            print(f"  重複除外: {removed}件")
            print(f"  処理後: {len(df_area_dedup)}件")

            # このエリアの最新のスナップショット日付を取得
            latest_date = df_area['snapshot_date'].max()
            print(f"  最新日付: {latest_date.strftime('%Y-%m-%d')}")

            # 最新日付のデータに存在する物件のキーを取得
            latest_df = df_area[df_area['snapshot_date'] == latest_date]
            latest_keys = set(latest_df[duplicate_keys].apply(tuple, axis=1))

            # 売却済フラグを追加
            df_area_dedup['売却済'] = df_area_dedup.apply(
                lambda row: 'N' if tuple(row[duplicate_keys]) in latest_keys else 'Y',
                axis=1
            )

            sold_count = (df_area_dedup['売却済'] == 'Y').sum()
            active_count = (df_area_dedup['売却済'] == 'N').sum()
            print(f"  売却済: {sold_count}件")
            print(f"  販売中: {active_count}件")

            processed_dfs.append(df_area_dedup)

        # 全エリアのデータを結合
        df_final = pd.concat(processed_dfs, ignore_index=True)

        print(f"\n{'=' * 60}")
        print(f"全エリア合計:")
        print(f"  重複除外後: {len(df_final)}件")
        print(f"  除外された重複: {len(df) - len(df_final)}件")
        print(f"  売却済: {(df_final['売却済'] == 'Y').sum()}件")
        print(f"  販売中: {(df_final['売却済'] == 'N').sum()}件")

        return df_final

    def extract_city_and_area(self, df):
        """所在地からCity（市区）とArea（町名）を抽出"""
        print("\n" + "="*60)
        print("City・Area情報の抽出")
        print("="*60)

        def parse_address(address):
            """
            所在地を解析してCityとAreaを抽出

            例: 東京都世田谷区下馬３
            → City: 世田谷区, Area: 世田谷区下馬

            例: 神奈川県川崎市宮前区初山
            → City: 川崎市宮前区, Area: 川崎市宮前区初山
            """
            if not address or pd.isna(address):
                return None, None

            import re

            # 都道府県を除去
            prefectures = ['北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                          '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                          '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
                          '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
                          '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                          '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
                          '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県']

            address_without_pref = address
            for pref in prefectures:
                if address.startswith(pref):
                    address_without_pref = address[len(pref):]
                    break

            # City（市区）を抽出
            # パターン1: ○○市○○区 (例: 川崎市宮前区)
            match = re.match(r'([^市]+市[^区]+区)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^市]+市[^区]+区[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            # パターン2: ○○区 (例: 世田谷区)
            match = re.match(r'([^区]+区)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^区]+区[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            # パターン3: ○○市 (例: 横浜市)
            match = re.match(r'([^市]+市)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^市]+市[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            return None, None

        # CityとAreaを抽出
        df[['City', 'Area']] = df['所在地'].apply(
            lambda x: pd.Series(parse_address(x))
        )

        # 統計情報を表示
        city_counts = df['City'].value_counts()
        print(f"\nCity数: {len(city_counts)}")
        print("\nCity別物件数（上位10件）:")
        for city, count in city_counts.head(10).items():
            print(f"  {city}: {count}件")

        area_counts = df['Area'].value_counts()
        print(f"\nArea数: {len(area_counts)}")
        print("\nArea別物件数（上位10件）:")
        for area, count in area_counts.head(10).items():
            print(f"  {area}: {count}件")

        return df

    def clean_outliers(self, df):
        """
        異常値をクリーニング

        :param df: データフレーム
        :return: クリーニング済みデータフレーム
        """
        print("\n" + "="*60)
        print("異常値のクリーニング")
        print("="*60)

        original_count = len(df)

        # 坪単価の異常値を除外
        MAX_UNIT_PRICE = 10000000  # 1,000万円/坪
        MIN_UNIT_PRICE = 100000    # 10万円/坪

        # 異常値の件数を確認
        high_outliers = df[df['坪単価（円/坪）'] > MAX_UNIT_PRICE]
        low_outliers = df[df['坪単価（円/坪）'] < MIN_UNIT_PRICE]

        if len(high_outliers) > 0:
            print(f"\n高額異常値を検出: {len(high_outliers)}件")
            for idx, row in high_outliers.iterrows():
                print(f"  - {row['物件名']}: {row['坪単価（円/坪）']:,.0f}円/坪")
                print(f"    販売価格: {row['販売価格']:,.0f}円, 土地面積: {row['土地面積（坪）']:.2f}坪")

        if len(low_outliers) > 0:
            print(f"\n低額異常値を検出: {len(low_outliers)}件")
            for idx, row in low_outliers.iterrows():
                print(f"  - {row['物件名']}: {row['坪単価（円/坪）']:,.0f}円/坪")
                print(f"    販売価格: {row['販売価格']:,.0f}円, 土地面積: {row['土地面積（坪）']:.2f}坪")

        # 異常値を除外（坪単価をNaNに設定）
        df.loc[df['坪単価（円/坪）'] > MAX_UNIT_PRICE, '坪単価（円/坪）'] = None
        df.loc[df['坪単価（円/坪）'] < MIN_UNIT_PRICE, '坪単価（円/坪）'] = None

        cleaned_count = df['坪単価（円/坪）'].notna().sum()
        removed_count = original_count - cleaned_count

        print(f"\n異常値除外結果:")
        print(f"  元データ: {original_count}件")
        print(f"  有効データ: {cleaned_count}件")
        print(f"  除外データ: {removed_count}件")

        return df

    def save_master_data(self, df):
        """マスターデータを保存"""
        output_path = os.path.join(self.output_dir, 'data', 'master_data_land.csv')
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"\n✓ マスターデータを保存: {output_path}")

        # 坪単価が空欄のデータを確認
        invalid_count = df['坪単価（円/坪）'].isna().sum()
        if invalid_count > 0:
            print(f"  ⚠ 坪単価が空欄のデータ: {invalid_count}件")
            invalid_path = os.path.join(self.output_dir, 'data', 'invalid_unit_price.csv')
            df_invalid = df[df['坪単価（円/坪）'].isna()].copy()
            df_invalid.to_csv(invalid_path, index=False, encoding='utf-8-sig')
            print(f"  ✓ 坪単価空欄データを保存: {invalid_path}")

        # 坪単価の統計情報（異常値の確認）
        valid_unit_prices = df['坪単価（円/坪）'].dropna()
        if len(valid_unit_prices) > 0:
            print(f"\n坪単価の統計:")
            print(f"  件数: {len(valid_unit_prices)}件")
            print(f"  最小: {valid_unit_prices.min():,.0f}円/坪")
            print(f"  最大: {valid_unit_prices.max():,.0f}円/坪")
            print(f"  平均: {valid_unit_prices.mean():,.0f}円/坪")
            print(f"  中央値: {valid_unit_prices.median():,.0f}円/坪")

            # 異常に高い値や低い値を警告
            MAX_REASONABLE = 5000000  # 500万円/坪（警告レベル）
            MIN_REASONABLE = 200000   # 20万円/坪（警告レベル）

            high_outliers = valid_unit_prices[valid_unit_prices > MAX_REASONABLE]
            low_outliers = valid_unit_prices[valid_unit_prices < MIN_REASONABLE]

            if len(high_outliers) > 0:
                print(f"  ⚠ 高額物件: {len(high_outliers)}件（{MAX_REASONABLE:,}円/坪超）")
                high_outlier_path = os.path.join(self.output_dir, 'data', 'high_price_outliers.csv')
                df[df['坪単価（円/坪）'] > MAX_REASONABLE].to_csv(high_outlier_path, index=False, encoding='utf-8-sig')
                print(f"    ✓ 高額物件データを保存: {high_outlier_path}")

            if len(low_outliers) > 0:
                print(f"  ⚠ 低額物件: {len(low_outliers)}件（{MIN_REASONABLE:,}円/坪未満）")
                low_outlier_path = os.path.join(self.output_dir, 'data', 'low_price_outliers.csv')
                df[df['坪単価（円/坪）'] < MIN_REASONABLE].to_csv(low_outlier_path, index=False, encoding='utf-8-sig')
                print(f"    ✓ 低額物件データを保存: {low_outlier_path}")

        # 売却済データのみを抽出して保存
        df_sold = df[df['売却済'] == 'Y']
        if len(df_sold) > 0:
            sold_path = os.path.join(self.output_dir, 'data', 'sold_land_properties.csv')
            df_sold.to_csv(sold_path, index=False, encoding='utf-8-sig')
            print(f"\n✓ 売却済データを保存: {sold_path} ({len(df_sold)}件)")

    def create_visualizations(self, df):
        """可視化を作成"""
        print("\n" + "="*60)
        print("可視化の作成")
        print("="*60)

        # 日本語フォント設定
        plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Hiragino Sans', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False

        df_active = df[df['売却済'] == 'N'].copy()

        # 1. City別の詳細可視化 (Box+Hist)
        self.create_city_visualizations(df_active)

        # 2. Area別の詳細可視化 (Box+Hist)
        self.create_area_visualizations(df_active)

        # 3. Area間の比較Boxplot (横向き、全エリア)
        self.create_area_comparison_visualizations(df_active)

    def _plot_dist_with_boxplot(self, data, ax_box, ax_hist, title, xlabel):
        """Boxplot(上)とHistogram(下)をセットで描画する内部メソッド"""
        # データのクリーニング（欠損値除去）
        clean_data = data.dropna()
        if len(clean_data) == 0:
            return

        median = clean_data.median()
        mean = clean_data.mean()

        # 1. Boxplot (上部)
        sns.boxplot(x=clean_data, ax=ax_box, orient='h',
                    showmeans=True,
                    meanprops={"marker":"o", "markerfacecolor":"white", "markeredgecolor":"black", "markersize":"6"})
        ax_box.set(xlabel='')
        ax_box.set_title(title)
        ax_box.grid(True, alpha=0.3)

        # 2. Histogram (下部)
        sns.histplot(clean_data, ax=ax_hist, kde=True, color='skyblue', edgecolor='black')

        # 中央値に縦線
        ax_hist.axvline(median, color='red', linestyle='--', linewidth=2, label=f'Median: {median:,.0f}')
        # 平均値に点線
        ax_hist.axvline(mean, color='green', linestyle=':', linewidth=2, label=f'Mean: {mean:,.0f}')

        ax_hist.set_xlabel(xlabel)
        ax_hist.set_ylabel('Frequency')
        ax_hist.legend()
        ax_hist.grid(True, alpha=0.3)

    def create_city_visualizations(self, df):
        """City別の可視化（土地用）"""
        print("\n[City別可視化]")
        cities = df['City'].dropna().unique()

        for city in cities:
            df_city = df[df['City'] == city]

            # 坪単価が有効なデータのみに絞る
            df_city_valid = df_city.dropna(subset=['坪単価（円/坪）'])

            if len(df_city_valid) < 3:
                print(f"  ⚠ {city}: データ不足（有効データ{len(df_city_valid)}件）- スキップ")
                continue

            print(f"  ✓ {city}: {len(df_city_valid)}件（元データ{len(df_city)}件）")

            # 2カラム(坪単価, 販売価格) × 2行(Box, Hist) の構成
            fig, axes = plt.subplots(2, 2, figsize=(16, 10),
                                     sharex='col',
                                     gridspec_kw={'height_ratios': [2, 8]})

            fig.suptitle(f'City: {city} - Land Market Analysis', fontsize=18)

            # 左側：坪単価
            self._plot_dist_with_boxplot(
                df_city_valid['坪単価（円/坪）'], axes[0, 0], axes[1, 0],
                'Land Unit Price Distribution', 'Yen / Tsubo'
            )

            # 右側：販売価格
            self._plot_dist_with_boxplot(
                df_city_valid['販売価格'], axes[0, 1], axes[1, 1],
                'Sales Price Distribution', 'Yen'
            )

            plt.tight_layout(rect=[0, 0.03, 1, 0.95])
            safe_filename = city.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'city', f'{safe_filename}_land.png')
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

    def create_area_visualizations(self, df):
        """Area別の可視化（土地用）"""
        print("\n[Area別可視化]")
        areas = df['Area'].dropna().unique()

        for area in areas:
            df_area = df[df['Area'] == area]

            # 坪単価が有効なデータのみに絞る
            df_area_valid = df_area.dropna(subset=['坪単価（円/坪）'])

            if len(df_area_valid) < 3:
                print(f"  ⚠ {area}: データ不足（有効データ{len(df_area_valid)}件）- スキップ")
                continue

            print(f"  ✓ {area}: {len(df_area_valid)}件（元データ{len(df_area)}件）")

            fig, axes = plt.subplots(2, 2, figsize=(16, 10),
                                     sharex='col',
                                     gridspec_kw={'height_ratios': [2, 8]})

            fig.suptitle(f'Area: {area} - Land Market Analysis', fontsize=18)

            self._plot_dist_with_boxplot(
                df_area_valid['坪単価（円/坪）'], axes[0, 0], axes[1, 0],
                'Land Unit Price Distribution', 'Yen / Tsubo'
            )

            self._plot_dist_with_boxplot(
                df_area_valid['販売価格'], axes[0, 1], axes[1, 1],
                'Sales Price Distribution', 'Yen'
            )

            plt.tight_layout(rect=[0, 0.03, 1, 0.95])
            safe_filename = area.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'area', f'{safe_filename}_land.png')
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

    def create_area_comparison_visualizations(self, df):
        """City内でのArea別比較Boxplot（全エリア表示・中央値順・横向き）"""
        print("\n[Area別比較可視化 (全エリア / Sorted by Median / Horizontal)]")
        cities = df['City'].dropna().unique()

        for city in cities:
            df_city = df[df['City'] == city].copy()

            # 坪単価が有効なデータのみ
            df_city_valid = df_city.dropna(subset=['坪単価（円/坪）'])

            if len(df_city_valid) == 0:
                print(f"  ⚠ {city}: 有効なデータなし - スキップ")
                continue

            # 全エリアを取得
            all_areas = df_city_valid['Area'].dropna().unique()
            num_displayed = len(all_areas)

            if num_displayed == 0:
                print(f"  ⚠ {city}: エリア情報なし - スキップ")
                continue

            print(f"  ✓ {city}: {num_displayed}エリア、{len(df_city_valid)}件（元データ{len(df_city)}件）")

            # 1. 中央値が高い順に全エリアを並び替え
            sorted_areas_by_median = (
                df_city_valid.groupby('Area')['坪単価（円/坪）']
                .median()
                .sort_values(ascending=False)
                .index
            )

            # 2. エリア数に応じてグラフの縦サイズを動的に決定
            dynamic_height = max(6, num_displayed * 0.45)
            plt.figure(figsize=(14, dynamic_height))

            # 横向きBoxplot
            sns.boxplot(
                data=df_city_valid,
                x='坪単価（円/坪）',
                y='Area',
                order=sorted_areas_by_median,
                showmeans=True,
                color='lightgray',
                orient='h',
                medianprops={'color': 'black', 'linewidth': 2},
                meanprops={"marker": "o", "markerfacecolor": "white", "markeredgecolor": "black", "markersize": "6"}
            )

            # 統計量を取得（件数、中央値、平均坪数、Q4）
            stats = df_city_valid.groupby('Area').agg({
                '坪単価（円/坪）': ['median', 'count', 'max'],
                '土地面積（坪）': 'mean'
            })

            # カラム名を簡略化
            stats.columns = ['median', 'count', 'q4', 'avg_tsubo']

            # 中央値の実数をQ4の横に表示
            for i, area in enumerate(sorted_areas_by_median):
                m_val = stats.loc[area, 'median']
                q4_val = stats.loc[area, 'q4']

                plt.text(
                    q4_val, i, f' {m_val:,.0f}',
                    ha='left', va='center',
                    color='red', fontweight='bold', fontsize=9
                )

            plt.title(f'Land Unit Price Comparison: {city} (All {num_displayed} Areas)', fontsize=16, pad=20)
            plt.xlabel('Yen / Tsubo (Red values = Median)')
            plt.ylabel('')

            # Y軸：エリア名（件数、平均坪数）
            new_labels = []
            for area in sorted_areas_by_median:
                count = int(stats.loc[area, 'count'])
                avg_tsubo = stats.loc[area, 'avg_tsubo']

                # 平均坪数が有効な場合のみ表示
                if pd.notna(avg_tsubo):
                    label = f'{area} ({count}件, {avg_tsubo:.1f}坪)'
                else:
                    label = f'{area} ({count}件)'

                new_labels.append(label)

            plt.yticks(range(num_displayed), new_labels, fontsize=9)

            plt.grid(True, axis='x', alpha=0.3)
            plt.margins(x=0.15)

            # 保存
            safe_filename = city.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'city', f'{safe_filename}_area_comp_all_median_h_land.png')
            plt.tight_layout()
            plt.savefig(output_path, dpi=150)
            plt.close()

            print(f"    ✓ 保存: {os.path.basename(output_path)}")

    def run_analysis(self):
        """分析を実行"""
        print("\n" + "="*60)
        print("Suumo 土地データ分析開始")
        print("="*60)

        # 1. CSVファイルを読み込んで統合
        df_all = self.load_and_merge_csvs()
        if df_all is None:
            return

        # 2. 重複処理と売却済判定
        df_processed = self.process_duplicates_and_sold(df_all)

        # 3. City・Area情報を抽出
        df_with_location = self.extract_city_and_area(df_processed)

        # 4. 異常値をクリーニング
        df_final = self.clean_outliers(df_with_location)

        # 5. マスターデータを保存
        self.save_master_data(df_final)

        # 6. 可視化を作成
        self.create_visualizations(df_final)

        print("\n" + "="*60)
        print("分析完了")
        print("="*60)
        print(f"\n出力先: {self.output_dir}/")
        print(f"  - data/master_data_land.csv: 統合マスターデータ")
        print(f"  - data/sold_land_properties.csv: 売却済物件データ")
        print(f"  - data/invalid_unit_price.csv: 坪単価空欄データ")
        print(f"  - data/high_price_outliers.csv: 高額物件データ（警告レベル）")
        print(f"  - data/low_price_outliers.csv: 低額物件データ（警告レベル）")
        print(f"  - city/: City別グラフ")
        print(f"  - area/: Area別グラフ")

        self.df_master = df_final
        return df_final


# 実行例
if __name__ == "__main__":
    # 分析を実行
    analyzer = SuumoLandDataAnalyzer(input_dir='Output_land', output_dir='analysis_land')
    df_master = analyzer.run_analysis()

    # マスターデータの確認
    if df_master is not None:
        print("\n" + "="*60)
        print("マスターデータサマリー")
        print("="*60)
        print(f"総件数: {len(df_master)}")
        print(f"販売中: {(df_master['売却済'] == 'N').sum()}件")
        print(f"売却済: {(df_master['売却済'] == 'Y').sum()}件")
        print(f"\nCity数: {df_master['City'].nunique()}")
        print(f"Area数: {df_master['Area'].nunique()}")

        # 坪単価の統計（販売中物件のみ）
        if '坪単価（円/坪）' in df_master.columns:
            print(f"\n坪単価統計（販売中物件）:")
            df_active = df_master[df_master['売却済'] == 'N']
            valid_prices = df_active['坪単価（円/坪）'].dropna()
            if len(valid_prices) > 0:
                print(f"  最小: {valid_prices.min():,.0f}円/坪")
                print(f"  最大: {valid_prices.max():,.0f}円/坪")
                print(f"  平均: {valid_prices.mean():,.0f}円/坪")
                print(f"  中央値: {valid_prices.median():,.0f}円/坪")
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.df_master = None

        # 出力フォルダを作成
        self.create_output_dirs()

    def create_output_dirs(self):
        """出力フォルダを作成"""
        dirs = [
            self.output_dir,
            os.path.join(self.output_dir, 'city'),
            os.path.join(self.output_dir, 'area'),
            os.path.join(self.output_dir, 'data')
        ]

        for dir_path in dirs:
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)
                print(f"'{dir_path}' フォルダを作成しました")

    def load_and_merge_csvs(self):
        """Output_landフォルダ内の全CSVを読み込んで統合"""
        print("\n" + "="*60)
        print("CSVファイルの読み込みと統合")
        print("="*60)

        # Output_landフォルダ内の全CSVファイルを取得
        csv_files = glob.glob(os.path.join(self.input_dir, '*.csv'))

        if not csv_files:
            print(f"エラー: '{self.input_dir}' フォルダにCSVファイルが見つかりません")
            return None

        print(f"\n{len(csv_files)}個のCSVファイルを発見:")
        for csv_file in csv_files:
            print(f"  - {os.path.basename(csv_file)}")

        # 全CSVを読み込んで結合
        df_list = []
        for csv_file in csv_files:
            try:
                df = pd.read_csv(csv_file, encoding='utf-8-sig')
                df_list.append(df)
                print(f"  ✓ {os.path.basename(csv_file)}: {len(df)}件")
            except Exception as e:
                print(f"  ✗ {os.path.basename(csv_file)}: エラー - {e}")

        if not df_list:
            print("エラー: 読み込めるCSVファイルがありませんでした")
            return None

        # 全データを結合
        df_all = pd.concat(df_list, ignore_index=True)
        print(f"\n統合後の総件数: {len(df_all)}件")

        return df_all

    def process_duplicates_and_sold(self, df):
        """重複処理と売却済判定（土地用）"""
        print("\n" + "="*60)
        print("重複処理と売却済判定")
        print("="*60)

        # snapshot_dateを日付型に変換
        df['snapshot_date'] = pd.to_datetime(df['snapshot_date'])

        # 重複判定用のキー（販売価格、土地面積（坪）、所在地）
        duplicate_keys = ['販売価格', '土地面積（坪）', '所在地']

        # 重複がある場合、最も古い日付のデータを残す
        print(f"\n重複チェック前: {len(df)}件")

        # 日付でソート（古い順）
        df_sorted = df.sort_values('snapshot_date')

        # 重複を削除（最初=最も古いものを残す）
        df_dedup = df_sorted.drop_duplicates(subset=duplicate_keys, keep='first')

        print(f"重複除外後: {len(df_dedup)}件")
        print(f"除外された重複: {len(df) - len(df_dedup)}件")

        # 売却済判定
        # 最新のスナップショット日付を取得
        latest_date = df['snapshot_date'].max()
        print(f"\n最新のスナップショット日付: {latest_date.strftime('%Y-%m-%d')}")

        # 最新日付のデータに存在する物件のキーを取得
        latest_df = df[df['snapshot_date'] == latest_date]
        latest_keys = set(latest_df[duplicate_keys].apply(tuple, axis=1))

        # 売却済フラグを追加
        df_dedup['売却済'] = df_dedup.apply(
            lambda row: 'N' if tuple(row[duplicate_keys]) in latest_keys else 'Y',
            axis=1
        )

        sold_count = (df_dedup['売却済'] == 'Y').sum()
        print(f"\n売却済物件: {sold_count}件")
        print(f"販売中物件: {len(df_dedup) - sold_count}件")

        return df_dedup

    def extract_city_and_area(self, df):
        """所在地からCity（市区）とArea（町名）を抽出"""
        print("\n" + "="*60)
        print("City・Area情報の抽出")
        print("="*60)

        def parse_address(address):
            """
            所在地を解析してCityとAreaを抽出

            例: 東京都世田谷区下馬３
            → City: 世田谷区, Area: 世田谷区下馬

            例: 神奈川県川崎市宮前区初山
            → City: 川崎市宮前区, Area: 川崎市宮前区初山
            """
            if not address or pd.isna(address):
                return None, None

            import re

            # 都道府県を除去
            prefectures = ['北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
                          '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
                          '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
                          '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
                          '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
                          '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
                          '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県']

            address_without_pref = address
            for pref in prefectures:
                if address.startswith(pref):
                    address_without_pref = address[len(pref):]
                    break

            # City（市区）を抽出
            # パターン1: ○○市○○区 (例: 川崎市宮前区)
            match = re.match(r'([^市]+市[^区]+区)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^市]+市[^区]+区[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            # パターン2: ○○区 (例: 世田谷区)
            match = re.match(r'([^区]+区)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^区]+区[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            # パターン3: ○○市 (例: 横浜市)
            match = re.match(r'([^市]+市)', address_without_pref)
            if match:
                city = match.group(1)
                # Area: City + 町名
                area_match = re.match(r'([^市]+市[^０-９0-9]+)', address_without_pref)
                area = area_match.group(1) if area_match else city
                return city, area

            return None, None

        # CityとAreaを抽出
        df[['City', 'Area']] = df['所在地'].apply(
            lambda x: pd.Series(parse_address(x))
        )

        # 統計情報を表示
        city_counts = df['City'].value_counts()
        print(f"\nCity数: {len(city_counts)}")
        print("\nCity別物件数（上位10件）:")
        for city, count in city_counts.head(10).items():
            print(f"  {city}: {count}件")

        area_counts = df['Area'].value_counts()
        print(f"\nArea数: {len(area_counts)}")
        print("\nArea別物件数（上位10件）:")
        for area, count in area_counts.head(10).items():
            print(f"  {area}: {count}件")

        return df

    def clean_outliers(self, df):
        """
        異常値をクリーニング

        :param df: データフレーム
        :return: クリーニング済みデータフレーム
        """
        print("\n" + "="*60)
        print("異常値のクリーニング")
        print("="*60)

        original_count = len(df)

        # 坪単価の異常値を除外
        MAX_UNIT_PRICE = 10000000  # 1,000万円/坪
        MIN_UNIT_PRICE = 100000    # 10万円/坪

        # 異常値の件数を確認
        high_outliers = df[df['坪単価（円/坪）'] > MAX_UNIT_PRICE]
        low_outliers = df[df['坪単価（円/坪）'] < MIN_UNIT_PRICE]

        if len(high_outliers) > 0:
            print(f"\n高額異常値を検出: {len(high_outliers)}件")
            for idx, row in high_outliers.iterrows():
                print(f"  - {row['物件名']}: {row['坪単価（円/坪）']:,.0f}円/坪")
                print(f"    販売価格: {row['販売価格']:,.0f}円, 土地面積: {row['土地面積（坪）']:.2f}坪")

        if len(low_outliers) > 0:
            print(f"\n低額異常値を検出: {len(low_outliers)}件")
            for idx, row in low_outliers.iterrows():
                print(f"  - {row['物件名']}: {row['坪単価（円/坪）']:,.0f}円/坪")
                print(f"    販売価格: {row['販売価格']:,.0f}円, 土地面積: {row['土地面積（坪）']:.2f}坪")

        # 異常値を除外（坪単価をNaNに設定）
        df.loc[df['坪単価（円/坪）'] > MAX_UNIT_PRICE, '坪単価（円/坪）'] = None
        df.loc[df['坪単価（円/坪）'] < MIN_UNIT_PRICE, '坪単価（円/坪）'] = None

        cleaned_count = df['坪単価（円/坪）'].notna().sum()
        removed_count = original_count - cleaned_count

        print(f"\n異常値除外結果:")
        print(f"  元データ: {original_count}件")
        print(f"  有効データ: {cleaned_count}件")
        print(f"  除外データ: {removed_count}件")

        return df

    def save_master_data(self, df):
        """マスターデータを保存"""
        output_path = os.path.join(self.output_dir, 'data', 'master_data_land.csv')
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"\n✓ マスターデータを保存: {output_path}")

        # 坪単価が空欄のデータを確認
        invalid_count = df['坪単価（円/坪）'].isna().sum()
        if invalid_count > 0:
            print(f"  ⚠ 坪単価が空欄のデータ: {invalid_count}件")
            invalid_path = os.path.join(self.output_dir, 'data', 'invalid_unit_price.csv')
            df_invalid = df[df['坪単価（円/坪）'].isna()].copy()
            df_invalid.to_csv(invalid_path, index=False, encoding='utf-8-sig')
            print(f"  ✓ 坪単価空欄データを保存: {invalid_path}")

        # 坪単価の統計情報（異常値の確認）
        valid_unit_prices = df['坪単価（円/坪）'].dropna()
        if len(valid_unit_prices) > 0:
            print(f"\n坪単価の統計:")
            print(f"  件数: {len(valid_unit_prices)}件")
            print(f"  最小: {valid_unit_prices.min():,.0f}円/坪")
            print(f"  最大: {valid_unit_prices.max():,.0f}円/坪")
            print(f"  平均: {valid_unit_prices.mean():,.0f}円/坪")
            print(f"  中央値: {valid_unit_prices.median():,.0f}円/坪")

            # 異常に高い値や低い値を警告
            MAX_REASONABLE = 5000000  # 500万円/坪（警告レベル）
            MIN_REASONABLE = 200000   # 20万円/坪（警告レベル）

            high_outliers = valid_unit_prices[valid_unit_prices > MAX_REASONABLE]
            low_outliers = valid_unit_prices[valid_unit_prices < MIN_REASONABLE]

            if len(high_outliers) > 0:
                print(f"  ⚠ 高額物件: {len(high_outliers)}件（{MAX_REASONABLE:,}円/坪超）")
                high_outlier_path = os.path.join(self.output_dir, 'data', 'high_price_outliers.csv')
                df[df['坪単価（円/坪）'] > MAX_REASONABLE].to_csv(high_outlier_path, index=False, encoding='utf-8-sig')
                print(f"    ✓ 高額物件データを保存: {high_outlier_path}")

            if len(low_outliers) > 0:
                print(f"  ⚠ 低額物件: {len(low_outliers)}件（{MIN_REASONABLE:,}円/坪未満）")
                low_outlier_path = os.path.join(self.output_dir, 'data', 'low_price_outliers.csv')
                df[df['坪単価（円/坪）'] < MIN_REASONABLE].to_csv(low_outlier_path, index=False, encoding='utf-8-sig')
                print(f"    ✓ 低額物件データを保存: {low_outlier_path}")

        # 売却済データのみを抽出して保存
        df_sold = df[df['売却済'] == 'Y']
        if len(df_sold) > 0:
            sold_path = os.path.join(self.output_dir, 'data', 'sold_land_properties.csv')
            df_sold.to_csv(sold_path, index=False, encoding='utf-8-sig')
            print(f"\n✓ 売却済データを保存: {sold_path} ({len(df_sold)}件)")

    def create_visualizations(self, df):
        """可視化を作成"""
        print("\n" + "="*60)
        print("可視化の作成")
        print("="*60)

        # 日本語フォント設定
        plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Hiragino Sans', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False

        df_active = df[df['売却済'] == 'N'].copy()

        # 1. City別の詳細可視化 (Box+Hist)
        self.create_city_visualizations(df_active)

        # 2. Area別の詳細可視化 (Box+Hist)
        self.create_area_visualizations(df_active)

        # 3. Area間の比較Boxplot (横向き、全エリア)
        self.create_area_comparison_visualizations(df_active)

    def _plot_dist_with_boxplot(self, data, ax_box, ax_hist, title, xlabel):
        """Boxplot(上)とHistogram(下)をセットで描画する内部メソッド"""
        # データのクリーニング（欠損値除去）
        clean_data = data.dropna()
        if len(clean_data) == 0:
            return

        median = clean_data.median()
        mean = clean_data.mean()

        # 1. Boxplot (上部)
        sns.boxplot(x=clean_data, ax=ax_box, orient='h',
                    showmeans=True,
                    meanprops={"marker":"o", "markerfacecolor":"white", "markeredgecolor":"black", "markersize":"6"})
        ax_box.set(xlabel='')
        ax_box.set_title(title)
        ax_box.grid(True, alpha=0.3)

        # 2. Histogram (下部)
        sns.histplot(clean_data, ax=ax_hist, kde=True, color='skyblue', edgecolor='black')

        # 中央値に縦線
        ax_hist.axvline(median, color='red', linestyle='--', linewidth=2, label=f'Median: {median:,.0f}')
        # 平均値に点線
        ax_hist.axvline(mean, color='green', linestyle=':', linewidth=2, label=f'Mean: {mean:,.0f}')

        ax_hist.set_xlabel(xlabel)
        ax_hist.set_ylabel('Frequency')
        ax_hist.legend()
        ax_hist.grid(True, alpha=0.3)

    def create_city_visualizations(self, df):
        """City別の可視化（土地用）"""
        print("\n[City別可視化]")
        cities = df['City'].dropna().unique()

        for city in cities:
            df_city = df[df['City'] == city]

            # 坪単価が有効なデータのみに絞る
            df_city_valid = df_city.dropna(subset=['坪単価（円/坪）'])

            if len(df_city_valid) < 3:
                print(f"  ⚠ {city}: データ不足（有効データ{len(df_city_valid)}件）- スキップ")
                continue

            print(f"  ✓ {city}: {len(df_city_valid)}件（元データ{len(df_city)}件）")

            # 2カラム(坪単価, 販売価格) × 2行(Box, Hist) の構成
            fig, axes = plt.subplots(2, 2, figsize=(16, 10),
                                     sharex='col',
                                     gridspec_kw={'height_ratios': [2, 8]})

            fig.suptitle(f'City: {city} - Land Market Analysis', fontsize=18)

            # 左側：坪単価
            self._plot_dist_with_boxplot(
                df_city_valid['坪単価（円/坪）'], axes[0, 0], axes[1, 0],
                'Land Unit Price Distribution', 'Yen / Tsubo'
            )

            # 右側：販売価格
            self._plot_dist_with_boxplot(
                df_city_valid['販売価格'], axes[0, 1], axes[1, 1],
                'Sales Price Distribution', 'Yen'
            )

            plt.tight_layout(rect=[0, 0.03, 1, 0.95])
            safe_filename = city.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'city', f'{safe_filename}_land.png')
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

    def create_area_visualizations(self, df):
        """Area別の可視化（土地用）"""
        print("\n[Area別可視化]")
        areas = df['Area'].dropna().unique()

        for area in areas:
            df_area = df[df['Area'] == area]

            # 坪単価が有効なデータのみに絞る
            df_area_valid = df_area.dropna(subset=['坪単価（円/坪）'])

            if len(df_area_valid) < 3:
                print(f"  ⚠ {area}: データ不足（有効データ{len(df_area_valid)}件）- スキップ")
                continue

            print(f"  ✓ {area}: {len(df_area_valid)}件（元データ{len(df_area)}件）")

            fig, axes = plt.subplots(2, 2, figsize=(16, 10),
                                     sharex='col',
                                     gridspec_kw={'height_ratios': [2, 8]})

            fig.suptitle(f'Area: {area} - Land Market Analysis', fontsize=18)

            self._plot_dist_with_boxplot(
                df_area_valid['坪単価（円/坪）'], axes[0, 0], axes[1, 0],
                'Land Unit Price Distribution', 'Yen / Tsubo'
            )

            self._plot_dist_with_boxplot(
                df_area_valid['販売価格'], axes[0, 1], axes[1, 1],
                'Sales Price Distribution', 'Yen'
            )

            plt.tight_layout(rect=[0, 0.03, 1, 0.95])
            safe_filename = area.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'area', f'{safe_filename}_land.png')
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

    def create_area_comparison_visualizations(self, df):
        """City内でのArea別比較Boxplot（全エリア表示・中央値順・横向き）"""
        print("\n[Area別比較可視化 (全エリア / Sorted by Median / Horizontal)]")
        cities = df['City'].dropna().unique()

        for city in cities:
            df_city = df[df['City'] == city].copy()

            # 坪単価が有効なデータのみ
            df_city_valid = df_city.dropna(subset=['坪単価（円/坪）'])

            if len(df_city_valid) == 0:
                print(f"  ⚠ {city}: 有効なデータなし - スキップ")
                continue

            # 全エリアを取得
            all_areas = df_city_valid['Area'].dropna().unique()
            num_displayed = len(all_areas)

            if num_displayed == 0:
                print(f"  ⚠ {city}: エリア情報なし - スキップ")
                continue

            print(f"  ✓ {city}: {num_displayed}エリア、{len(df_city_valid)}件（元データ{len(df_city)}件）")

            # 1. 中央値が高い順に全エリアを並び替え
            sorted_areas_by_median = (
                df_city_valid.groupby('Area')['坪単価（円/坪）']
                .median()
                .sort_values(ascending=False)
                .index
            )

            # 2. エリア数に応じてグラフの縦サイズを動的に決定
            dynamic_height = max(6, num_displayed * 0.45)
            plt.figure(figsize=(14, dynamic_height))

            # 横向きBoxplot
            sns.boxplot(
                data=df_city_valid,
                x='坪単価（円/坪）',
                y='Area',
                order=sorted_areas_by_median,
                showmeans=True,
                color='lightgray',
                orient='h',
                medianprops={'color': 'black', 'linewidth': 2},
                meanprops={"marker": "o", "markerfacecolor": "white", "markeredgecolor": "black", "markersize": "6"}
            )

            # 統計量を取得
            stats = df_city_valid.groupby('Area')['坪単価（円/坪）'].agg(
                median='median',
                count='count',
                q4='max'
            )

            # 中央値の実数をQ4の横に表示
            for i, area in enumerate(sorted_areas_by_median):
                m_val = stats.loc[area, 'median']
                q4_val = stats.loc[area, 'q4']

                plt.text(
                    q4_val, i, f' {m_val:,.0f}',
                    ha='left', va='center',
                    color='red', fontweight='bold', fontsize=9
                )

            plt.title(f'Land Unit Price Comparison: {city} (All {num_displayed} Areas)', fontsize=16, pad=20)
            plt.xlabel('Yen / Tsubo (Red values = Median)')
            plt.ylabel('')

            # Y軸：全エリア名 + 件数
            new_labels = [f'{area} ({int(stats.loc[area, "count"])}件)' for area in sorted_areas_by_median]
            plt.yticks(range(num_displayed), new_labels, fontsize=9)

            plt.grid(True, axis='x', alpha=0.3)
            plt.margins(x=0.15)

            # 保存
            safe_filename = city.replace('/', '_').replace('\\', '_')
            output_path = os.path.join(self.output_dir, 'city', f'{safe_filename}_area_comp_all_median_h_land.png')
            plt.tight_layout()
            plt.savefig(output_path, dpi=150)
            plt.close()

    def run_analysis(self):
        """分析を実行"""
        print("\n" + "="*60)
        print("Suumo 土地データ分析開始")
        print("="*60)

        # 1. CSVファイルを読み込んで統合
        df_all = self.load_and_merge_csvs()
        if df_all is None:
            return

        # 2. 重複処理と売却済判定
        df_processed = self.process_duplicates_and_sold(df_all)

        # 3. City・Area情報を抽出
        df_with_location = self.extract_city_and_area(df_processed)

        # 4. 異常値をクリーニング
        df_final = self.clean_outliers(df_with_location)

        # 5. マスターデータを保存
        self.save_master_data(df_final)

        # 6. 可視化を作成
        self.create_visualizations(df_final)

        print("\n" + "="*60)
        print("分析完了")
        print("="*60)
        print(f"\n出力先: {self.output_dir}/")
        print(f"  - data/master_data_land.csv: 統合マスターデータ")
        print(f"  - data/sold_land_properties.csv: 売却済物件データ")
        print(f"  - data/invalid_unit_price.csv: 坪単価空欄データ")
        print(f"  - data/high_price_outliers.csv: 高額物件データ（警告レベル）")
        print(f"  - data/low_price_outliers.csv: 低額物件データ（警告レベル）")
        print(f"  - city/: City別グラフ")
        print(f"  - area/: Area別グラフ")

        self.df_master = df_final
        return df_final


# 実行例
if __name__ == "__main__":
    # 分析を実行
    analyzer = SuumoLandDataAnalyzer(input_dir='Output_land', output_dir='analysis_land')
    df_master = analyzer.run_analysis()

    # マスターデータの確認
    if df_master is not None:
        print("\n" + "="*60)
        print("マスターデータサマリー")
        print("="*60)
        print(f"総件数: {len(df_master)}")
        print(f"販売中: {(df_master['売却済'] == 'N').sum()}件")
        print(f"売却済: {(df_master['売却済'] == 'Y').sum()}件")
        print(f"\nCity数: {df_master['City'].nunique()}")
        print(f"Area数: {df_master['Area'].nunique()}")

        # 坪単価の統計（販売中物件のみ）
        if '坪単価（円/坪）' in df_master.columns:
            print(f"\n坪単価統計（販売中物件）:")
            df_active = df_master[df_master['売却済'] == 'N']
            valid_prices = df_active['坪単価（円/坪）'].dropna()
            if len(valid_prices) > 0:
                print(f"  最小: {valid_prices.min():,.0f}円/坪")
                print(f"  最大: {valid_prices.max():,.0f}円/坪")
                print(f"  平均: {valid_prices.mean():,.0f}円/坪")
                print(f"  中央値: {valid_prices.median():,.0f}円/坪")