# nerdi

Niri + Noctalia。水色のアクセント、半透明の浮遊バー、自動表示Dock、8pxの角丸、16pxの余白。現在の壁紙・配色を使い、CachyOSのNiri設定の余白とアニメーションを取り入れています。

![Nerdi Rice demo](docs/rice.gif)

Niri + Noctaliaの実画面を分離セッションで撮影。Dock、Nvim・spf、横スクロール、Overview、ワークスペース切替、ランチャーを23秒にまとめています。[静止画](docs/screenshot.png)。

ウィンドウの角丸は8px。spfの背景透過も有効にしています。Kittyとspfの背景は不透明度82%、Firefox等のブラウザーは選択中94%・非選択中86%です。

Hyprland環境は [hyprnerd](https://github.com/hama6767/hyprnerd) に残し、こちらにはNiri用の設定と小さな補助コマンドだけを置きます。Noctalia 5はネイティブ版のため、この構成にQuickshellやDMSは不要です。

## インストール

対象は **x86_64のArch / CachyOS、Ubuntu 24.04 / 26.04**。既存のHyprlandと併用できます。端末から実行してください。

最小構成から始める場合は、先にGitとPythonを用意します（Ubuntu: `sudo apt-get install -y git python3`、Arch: `sudo pacman -Syu --needed git python`）。

```bash
git clone https://github.com/hama6767/nerdi.git
cd nerdi
python3 setup.py --check
python3 setup.py --apply
```

終了後、次回ログイン時のセッション一覧から **Nerdi (Niri + Noctalia)** を選びます。インストーラはログアウト・再起動を行いません。SDDMが未設定の新規環境では、インストールと次回起動時の有効化を行います。既存のディスプレイマネージャーを置き換えません。ログイン背景は共通の設定スクリプトで黒にします。

- **Arch / CachyOS:** 公式リポジトリの `niri`、`noctalia`、`xwayland-satellite` を導入します。部分アップグレードを避けるため `pacman -Syu` を使用します。
- **Ubuntu:** 固定したソースをSHA-256検証後、`~/.local/opt/nerdi-runtime` にビルドします。24.04で不足するライブラリもこの領域に入れ、OSのWirePlumber等を置き換えません。初回はコンパイルに時間と数GBの作業領域が必要です。ソース・ビルド結果は `.cache` に保持し、再実行時に使います。
- システムパッケージとログインセッション登録だけ `sudo` を使います。それ以外は通常ユーザーで実行します。
- OSのパッケージは更新されます。固定するのは共通ツールのコミット、取得バイナリ、Ubuntu用ソースです。完全なOSイメージの固定ではありません。

共通ツールだけを導入する場合:

```bash
python3 setup.py --apply --foundation-only
```

## 引き継ぐ機能

|項目|内容|
|---|---|
|外部ツール|Nvim、LazyVim、LazyGit、LazyDon、spf、Atuin、ripgrep、fd、tree-sitter|
|エディタ・シェル|相対行番号、既定エディタNvim、spf終了時のcd、起動時neofetchなし|
|日本語入力|Fcitx5 + Mozc、Ctrl+Space|
|デスクトップ|Noctaliaのバー・Dock・ランチャー・通知・トレイ・クリップボード・天気・音量・明るさ|
|バッテリー|UPowerによる自動検出・残量表示。BAT0固定ではなく端末の電源用バッテリーを選択|
|画面操作|Niriのスクロール配置、画面ごとの動的ワークスペース、Vim/矢印キーのフォーカス移動|
|保護操作|ブラウザーの二度押し終了、一時的な黒壁紙、設定のバックアップと復元|
|GitHub SSH|端末ごとの暗号化鍵と公開鍵登録。`nerdi ssh` で共通の実装を使用|

外部ソフトは `dependencies.lock.json` に記録したhyprnerdのコミットから**同じ `bootstrap.py`** を呼び出します。バージョン一覧やLazyVim設定をこのリポジトリへ複製しません。既存のHyprnerd導入済みツールも同じ保存先を使います。

ワークスペースはNiri標準の画面別動作です。Hyprnerd独自の全画面同期モード、作業セット登録アプリ、充電上限の専用画面は移植していません。ワークスペース表示は各バーのある画面だけを表示し、選択中の画面を水色で強調します。アプリ一覧はNiriのOverviewとNoctaliaのDockを使います。

## 操作

|キー|動作|
|---|---|
|Super+Enter|ターミナル（Kittyの同一プロセスを再利用）|
|Super+D / Space|アプリ検索|
|Super+H/J/K/L / 矢印|ウィンドウ選択。端では隣のモニターへ|
|Super+Shift+左右|列を移動。端では隣のモニターへ|
|Super+Shift+上下|列内のウィンドウを上下移動|
|Super+Ctrl+H/J/K/L|列・ウィンドウ移動のVim版|
|Super+Ctrl+Shift+矢印|選択した列またはウィンドウを別モニターへ|
|Super+Tab / Shift+Tab|現在の画面のワークスペースを切替|
|Super+1…9 / Super+Shift+1…9|ワークスペース選択 / ウィンドウ移動|
|Super+A|Overview|
|Super+F / Shift+F|全画面 / 自由配置|
|Super+R / C / W|列幅 / 中央へ / タブ表示|
|Super+Q|閉じる。Firefox/Chrome/Vivaldi等は同じ窓で3秒以内に2回|
|Super+Shift+M|黒壁紙へ切替。もう一度で元の各画面の壁紙へ|
|Super+Shift+H|ショートカット表示|
|Super+,|Noctalia設定|
|Super+Ctrl+B|コントロールセンター|
|Super+V / N|クリップボード / 通知|
|Super+Shift+S / Print|範囲スクリーンショット|
|Super+Escape|ロック（黒背景）|
|Alt+Tab / Alt+Shift+Tab|ウィンドウ切替|

## 調整・更新・復元

Noctaliaの設定画面から透過、Dock、天気、画面ごとの明るさを調整できます。モニター配置はNiriの `outputs.kdl` で指定します。天気は初期値Tallinn、摂氏、30分更新です。**Settings → Location** で変更できます。IP位置推定は無効です。

設定の優先順位:

- `~/.config/noctalia/nerdi.toml`: このリポジトリの初期設定。
- `~/.local/state/noctalia/settings.toml`: Noctaliaの画面から変更した内容。再導入時も保持。
- `~/.config/niri/outputs.kdl` / `local.kdl`: モニター・個別設定用。再導入時も保持。既定の `config.kdl` は管理対象。

```bash
git pull --ff-only
python3 setup.py --apply
nerdi doctor
```

直前のデスクトップ設定へ戻すには `nerdi rollback`。バックアップは `~/.local/state/nerdi/backups/`。導入後に手編集されたファイルは上書きせず停止します。共通ツール側のバックアップは `~/.local/state/hyprnerd/bootstrap-backups/` にあります。復元はデスクトップ設定が対象で、OSパッケージのアンインストールは行いません。

開発用の `--skip-packages` はシステムへの変更を省きます。`--skip-runtime --runtime-prefix PATH` で事前ビルド済みランタイムを利用できます。これらの省略オプションでは、必要なパッケージとログインセッション登録を別途用意してください。

## 検証

```bash
python3 scripts/check.py
python3 scripts/check.py --native  # niri / noctalia がPATHにある環境
```

通常CIはUbuntu 24.04/26.04で短い回帰テスト、Archで実際のNiri/Noctaliaの設定・配色検証を実行します。共通ツールの実導入とUbuntuのネイティブビルドは関連ファイルの変更時だけ実行し、ダウンロードとビルド結果をキャッシュします。手動実行では全項目を確認できます。検証項目はGitHub ActionsのSummaryに日本語で表示します。

## 出典

- [Niri](https://github.com/niri-wm/niri) / [Noctalia](https://github.com/noctalia-dev/noctalia)
- [CachyOS niri settings](https://github.com/CachyOS/cachyos-niri-settings): 余白・角丸と `config/animations.kdl` の元設定。参照コミットはロックファイルに記載。
- [JaKooLit](https://github.com/JaKooLit)由来の既存hyprnerd環境: 壁紙・フォント・配色。

コードはGPL-3.0-or-later。壁紙は既存環境のユーザー提供素材で、コードのライセンスによる再許諾の対象ではありません。フォントは共通リポジトリに同梱された各ライセンスに従います。
