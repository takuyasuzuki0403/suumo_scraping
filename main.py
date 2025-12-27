# Main.py
from tokyo_areas import get_areas, get_multiple_areas
from suumo_land_scraper import SuumoLandScraper
from suumo_land_analyzer import SuumoLandDataAnalyzer
from suumo_house_scraper import SuumoScraper
from suumo_house_analyzer import SuumoDataAnalyzer

def main():
    # ===== ステップ1: エリアの選択 =====
    print("="*60)
    print("ステップ1: エリアの選択")
    print("="*60)

    # パターン1: 単一の区のすべてのエリアを取得
    areas = get_areas('世田谷区')

    # パターン2: 複数の区のすべてのエリアを取得（以下のコメントを外す）
    #areas = get_multiple_areas(['世田谷区', '渋谷区', '目黒区'])

    # パターン3: 個別にエリアを指定する場合（以下のコメントを外す）
    #areas = ['世田谷区下馬']

    print(f"\n選択されたエリア数: {len(areas)}")
    for i, area in enumerate(areas, 1):
        print(f"  {i}. {area}")

    # ===== ステップ2: 土地データのスクレイピング =====
    print("\n" + "="*60)
    print("ステップ2: 土地データのスクレイピングを開始します")
    print("="*60 + "\n")

    # 各エリアに対して土地スクレイピングを実行
    for area in areas:
        print(f"\n{'#'*60}")
        print(f"# エリア: {area} (土地)")
        print(f"{'#'*60}\n")

        scraper = SuumoLandScraper(area_keyword=area)
        scraper.scrape(max_pages=5)  # 最大5ページまで取得
        scraper.save_to_csv()

        print(f"\n✓ {area} の土地データ取得が完了しました\n")

    print("\n" + "="*60)
    print("すべてのエリアの土地スクレイピングが完了しました")
    print("="*60)

    # ===== ステップ3: 土地データの分析 =====
    print("\n" + "="*60)
    print("ステップ3: 土地データの分析を開始します")
    print("="*60 + "\n")

    # 分析を実行
    land_analyzer = SuumoLandDataAnalyzer(input_dir='Output_land', output_dir='analysis_land')
    df_land_master = land_analyzer.run_analysis()

    # 土地データの分析結果サマリー
    if df_land_master is not None:
        print("\n" + "="*60)
        print("土地データ分析結果サマリー")
        print("="*60)
        print(f"\n総件数: {len(df_land_master)}")
        print(f"販売中: {(df_land_master['売却済'] == 'N').sum()}件")
        print(f"売却済: {(df_land_master['売却済'] == 'Y').sum()}件")
        print(f"\nCity数: {df_land_master['City'].nunique()}")
        print(f"Area数: {df_land_master['Area'].nunique()}")

        # 坪単価の統計（販売中物件のみ）
        if '坪単価（円/坪）' in df_land_master.columns:
            print(f"\n坪単価統計（販売中物件）:")
            df_active = df_land_master[df_land_master['売却済'] == 'N']
            valid_prices = df_active['坪単価（円/坪）'].dropna()
            if len(valid_prices) > 0:
                print(f"  件数: {len(valid_prices)}件")
                print(f"  最小: {valid_prices.min():,.0f}円/坪")
                print(f"  最大: {valid_prices.max():,.0f}円/坪")
                print(f"  平均: {valid_prices.mean():,.0f}円/坪")
                print(f"  中央値: {valid_prices.median():,.0f}円/坪")

    # ===== ステップ4: 建売住宅データのスクレイピング =====
    print("\n" + "="*60)
    print("ステップ4: 戸建住宅データのスクレイピングを開始します")
    print("="*60 + "\n")

    # 各エリアに対して建売住宅スクレイピングを実行
    for area in areas:
        print(f"\n{'#'*60}")
        print(f"# エリア: {area} (戸建住宅)")
        print(f"{'#'*60}\n")

        house_scraper = SuumoScraper(
            area_keyword=area,
            land_master_path='analysis_land/data/master_data_land.csv'
        )
        house_scraper.scrape(max_pages=5)  # 最大5ページまで取得
        house_scraper.save_to_csv()

        print(f"\n✓ {area} の戸建住宅データ取得が完了しました\n")

    print("\n" + "="*60)
    print("すべてのエリアの戸建住宅スクレイピングが完了しました")
    print("="*60)

    # ===== ステップ5: 建売住宅データの分析 =====
    print("\n" + "="*60)
    print("ステップ5: 戸建住宅データの分析を開始します")
    print("="*60 + "\n")

    # 分析を実行
    house_analyzer = SuumoDataAnalyzer(input_dir='output', output_dir='analysis')
    df_house_master = house_analyzer.run_analysis()

    # 建売住宅データの分析結果サマリー
    if df_house_master is not None:
        print("\n" + "="*60)
        print("戸建住宅データ分析結果サマリー")
        print("="*60)
        print(f"\n総件数: {len(df_house_master)}")
        print(f"販売中: {(df_house_master['売却済'] == 'N').sum()}件")
        print(f"売却済: {(df_house_master['売却済'] == 'Y').sum()}件")
        print(f"\nCity数: {df_house_master['City'].nunique()}")
        print(f"Area数: {df_house_master['Area'].nunique()}")

        # 販売価格の統計（販売中物件のみ）
        if '販売価格' in df_house_master.columns:
            print(f"\n販売価格統計（販売中物件）:")
            df_active = df_house_master[df_house_master['売却済'] == 'N']
            valid_prices = df_active['販売価格'].dropna()
            if len(valid_prices) > 0:
                print(f"  件数: {len(valid_prices)}件")
                print(f"  最小: {valid_prices.min():,.0f}円")
                print(f"  最大: {valid_prices.max():,.0f}円")
                print(f"  平均: {valid_prices.mean():,.0f}円")
                print(f"  中央値: {valid_prices.median():,.0f}円")

        # 土地値比率の統計（販売中物件のみ）
        if '土地値比率' in df_house_master.columns:
            print(f"\n土地値比率統計（販売中物件）:")
            df_active = df_house_master[df_house_master['売却済'] == 'N']
            valid_ratios = df_active['土地値比率'].dropna()
            if len(valid_ratios) > 0:
                print(f"  件数: {len(valid_ratios)}件")
                print(f"  最小: {valid_ratios.min():.2%}")
                print(f"  最大: {valid_ratios.max():.2%}")
                print(f"  平均: {valid_ratios.mean():.2%}")
                print(f"  中央値: {valid_ratios.median():.2%}")

    # ===== ステップ6: 最終結果サマリー =====
    print("\n" + "="*60)
    print("ステップ6: 最終結果サマリー")
    print("="*60)
    print(f"\n処理完了したエリア数: {len(areas)}")
    for i, area in enumerate(areas, 1):
        print(f"  {i}. {area}")

    print("\n" + "="*60)
    print("すべての処理が完了しました！")
    print("="*60)
    print(f"\n出力ファイル:")
    print(f"\n  【土地データ】")
    print(f"    - Output_land/: スクレイピングデータ（CSV）")
    print(f"    - analysis_land/data/: 分析データ（CSV）")
    print(f"    - analysis_land/city/: City別グラフ（PNG）")
    print(f"    - analysis_land/area/: Area別グラフ（PNG）")
    print(f"\n  【建売住宅データ】")
    print(f"    - output/: スクレイピングデータ（CSV）")
    print(f"    - analysis/data/: 分析データ（CSV）")
    print(f"    - analysis/city/: City別グラフ（PNG）")
    print(f"    - analysis/area/: Area別グラフ（PNG）")


if __name__ == "__main__":
    main()