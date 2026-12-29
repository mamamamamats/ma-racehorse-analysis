from pathlib import Path
import json,hashlib,gzip,collections
P=Path(__file__).resolve().parent;R=P.parents[2];d=json.loads((P/'diagnostics.json').read_text());cases=json.loads(gzip.decompress((P/'all-race-estimated-candidates.json.gz').read_bytes()));four=['win','place','wide','quinella'];central=sum(any(c['type'] in four for c in r['candidates']) for r in cases);low=sum(any(c['type'] in four and c['lowerScenario']*c['probability']>1 for c in r['candidates']) for r in cases)
text='''# 確定配当からの推定配当・複合配分の試験表示

## 実装した表示

予想アシストの必要倍率一覧へ「配当実績から購入配分を試算（試験）」を追加。単勝・複勝・ワイド・馬連を混合し、総資金5万円・1/4ケリー・1R上限1,000円・100円単位で配分。実オッズの自動取得はない。残額は使い切らない。三連複は推定配当比較だけに留める。

初期値は低めシナリオ。利用者が中心推定へ切替可能。推定配当幅・中心値・採算に必要な倍率・配分額・仮定上の回収率と収支マイナス率を区別する。各買い目の実オッズが必要倍率未満なら見送り。ただし実価格が変われば、この配分が最適という意味でもない。

## 単勝からワイドを換算するモデルとの違い

保存済み履歴HTMLを調べ、標準予想と馬番/馬名/本人着順の全頭集合・日付が完全一致する最終単勝オッズ表は1レースだけ。単勝2頭からワイドを換算する回帰の検証には不足。履歴オッズ55頭分の一部を全市場の価格表として扱わない。

代わりに、公開標準予想255R（旧152・現行103）と確定配当から、**的中した場合の条件付き配当**を学習する試作を実装。全組合せの実市場価格を再現したものではない。配当側は確率モデルの逆数をそのまま流用せず、確定配当を別の教師とする。

## 学習方法

採点方式×券種ごとにlog(100円払戻÷100)を目的変数とするridge回帰。特徴量は選択馬のレース内平均からのスコア差の平均/最小、選択馬同士の差、頭数、スコア欠損率。特徴量定義・ridge1は初期の設計で、利益最大化による探索で決めた値ではない。log予測を指数に戻し、学習残差のexp平均で補正する。

先行する日付だけで学習し、次の日付の**的中配当**を予測した誤差を集計する。最低30Rから開始。表示幅はそのlog残差10〜90%点。これは参考シナリオであり、個別予測の80%保証区間ではない。発走前のスコア保存時刻自体は未認証で、前向き運用成績ではない。的中した組合せしか配当を観測しておらず、全組合せの市場オッズ誤差とは呼ばない。

|現行方式・券種|学習R|配当例数|日付順検証例数|誤差倍率の中央値|実配当の1/2〜2倍内|
|---|---:|---:|---:|---:|---:|
'''
labels={'win':'単勝','place':'複勝','wide':'ワイド','quinella':'馬連','trio':'三連複'}
for kind,m in d['shared-six-race-level-v3'].items():text+=f"|{labels[kind]}|{m['trainRaces']}|{m['trainSamples']}|{m['heldoutSamples']}|{m['medianMultiplicativeError']:.2f}倍|{m['withinFactor2']*100:.1f}%|\n"
text+='''
誤差倍率の中央値は exp(median(abs(log(予測/実配当))))。点推定のみを実オッズのように表示しない理由がこの誤差幅にある。[検証台帳](payout-validation-ledger.json.gz)／[方式別指標](diagnostics.json)。

## 配分とリスク

仮定した配当×モデル推定的中率が1を超える買い目のうち、最大12件を仮定上の回収率順で比較。上位印には限定しない。全馬PLの上位3着シナリオから同時的中・排他を維持し、同じ的中パターンを確率合算して期待対数資産を制約付きで最大化する。通常ケリーの配分を1/4へ縮小後、100円単位へ切り捨てる。数値計算非収束は保留し、予算を超えない。12件への事前絞り込みがあるので全市場の大域最適とは主張しない。

高配当域：表示幅上側が1,000倍を超えるか、入力特徴量が観測範囲を外れる買い目は配分対象外。「1,000倍以上の配当を保証」等の下限を捏造しない。1,000倍は試験表示の仮上限であり学習済み最適値ではない。スコア未評価馬も順位分布の分母に残すが、その馬の買い目は出さない。
'''
text+=f'\n現行103Rへ今回の全データ学習モデルを当てた感度確認では、4券種の中心推定で候補があるのは{central}R、低めシナリオでは{low}R。これは独立テストの回収率ではなく、初期の保守的表示では全て見送りになることを示す。候補を出すために低め係数を弱めてはいない。\n'
text+='''
[操作確認画面](preview.html)は中心推定で候補が出る過去レースを意図して選んだデモであり、成績証明ではない。仮定配当での表示回収率を実測回収率と混同しない。実期待値の精度には、結果確率と配当推定の両方の誤差が影響する。

## 更新・検証・公開

週次の既存update-ticket-calibration.pyが両カタログを同じ公開資料から更新し、旧版を退避。失敗時は両方復元。週次タスクのcommit/push許可対象へ estimated-payout-catalog.json を追加し、日程は維持。採点式・印・保存予想・本文・DBは変更しない。

関連JS31テスト、週次集計Python8テスト、デスクトップ/390pxの操作・シナリオ切替・横はみ出し・ページ例外・外部通信遮断を確認。スクリーンショットとbrowser-validation.json参照。Firestore接続/読書0、課金変更なし。

再現: audit.py、`python scripts/fit-estimated-payouts.py --out maintenance/prediction-research/<新規実行>`。配当の全組合せ価格表や単勝入力が後で利用可能になれば、今回の条件付き配当モデルと別に市場価格モデルを検証する。
''';(P/'README.md').write_text(text)
(P/'validation.json').write_text(json.dumps({'jsTests':31,'weeklyPythonTests':8,'browserPassed':True,'dbReads':0,'dbWrites':0,'actualOddsConnected':False,'marketQuoteAccuracyValidated':False,'prospectiveProfitValidated':False,'currentEngineCentralScenarioCandidateRaces':central,'currentEngineLowScenarioCandidateRaces':low,'weeklyRefitIntegrated':True},indent=2)+'\n')
(P/'artifact-hashes.json').write_text(json.dumps({str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P.iterdir()) if p.is_file() and p.name not in ['artifact-hashes.json','public-verification.json']},indent=2)+'\n')
print(central,low)
