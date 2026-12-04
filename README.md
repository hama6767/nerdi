# nerdi

Niri + Noctalia。水色のアクセント、半透明の浮遊バー、自動表示Dock、8pxの角丸、12pxの余白。Hyprnerdの壁紙・配色・アプリ別透過と、CachyOS由来のアニメーションを使います。

![Nerdi Rice demo](docs/rice.gif)

Niri + Noctaliaの実画面を分離セッションで撮影。Dock、Nvim・spf、横スクロール、Overview、ワークスペース切替、ランチャーを23秒にまとめています。[静止画](docs/screenshot.png)。

端末のウィンドウ全体を選択中80%・非選択中63%の不透明度にしています。LazyDon・LazyGitなどが独自に描く背景も透けます。KittyはHyprnerdと同じ黒背景・背景不透明度90%・内側余白4pxで、Nvimとspfの背景透過も有効です。Firefoxは90% / 63%、Chrome・Vivaldi・Dolphinは90% / 72%。ANSI配色は赤・緑・黄の意味を保ち、水色だけデスクトップのアクセントに揃えます。非選択時はHyprland側の全体不透明度90%の乗算も含めた値です。全画面時はNiri標準でウィンドウ全体への透過を解除します。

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

### Neovim で C / C++ を開発する

共通ツールの導入時に CMake と LazyVim の clangd 設定を追加します。新しい Nerdi セッションでは、CMake が Makefile または Ninja を生成するときに `compile_commands.json` も出力します。プロジェクトのルートで `cmake -S . -B build` を実行すると、clangd がヘッダーの検索先やコンパイルオプションを読み取れます。

既存の CMake ビルドに適用する場合は `cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON` を実行します。ROS 2 の colcon ワークスペースでは、通常のビルドで使う `cmake-args` に `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` を追加して再ビルドしてください。colcon が各パッケージの設定を `build/compile_commands.json` に集約します。すでに開いている Neovim には `:lsp restart clangd` で反映できます。

## 引き継ぐ機能

|項目|内容|
|---|---|
|外部ツール|Nvim、LazyVim、LazyGit、LazyDon、spf、Atuin、ripgrep、fd、tree-sitter|
|エディタ・シェル|相対行番号、既定エディタNvim、spfのTokyo Nightテーマ・終了時のcd、起動時neofetchなし|
|日本語入力|Fcitx5 + Mozc、Ctrl+Space|
|デスクトップ|Noctaliaのバー・Dock・ランチャー・通知・トレイ・クリップボード・天気・音量・明るさ|
|バッテリー|UPowerによる自動検出・残量表示。BAT0固定ではなく端末の電源用バッテリーを選択|
|画面操作|Niriのスクロール配置、画面ごとの動的ワークスペース、Vim/矢印キーのフォーカス移動|
|保護操作|ブラウザーの二度押し終了、一時的な黒壁紙、設定のバックアップと復元|
|GitHub SSH|端末ごとの暗号化鍵と公開鍵登録。`nerdi ssh` で共通の実装を使用|

外部ソフトは `dependencies.lock.json` に記録したhyprnerdのコミットから**同じ `bootstrap.py`** を呼び出します。バージョン一覧やLazyVim設定をこのリポジトリへ複製しません。既存のHyprnerd導入済みツールも同じ保存先を使います。

ワークスペースはNiri標準の画面別動作です。Hyprnerd独自の全画面同期モード、作業セット登録アプリ、充電上限の専用画面は移植していません。ワークスペース表示は各バーのある画面だけを表示し、選択中の画面を水色で強調します。アプリ一覧はNiriのOverviewとNoctaliaのDockを使います。

## 操作

`Super` はWindowsキーです。フォーカス・移動・サイズ変更はNiri標準の操作を基本にし、ファイラー起動や方向キーでのサイズ変更はHyprlandと同じキーも使えます。`Super+Shift+H` に主な操作を表示します。

|キー|動作|
|---|---|
|Super+Enter / Super+T|ターミナル（Kittyの同一プロセスを再利用）|
|Super+D / Space|アプリ検索|
|Super+P|モニター配置（nwg-displays）|
|Super+E|ファイラー（Dolphin）|
|Super+Ctrl+E|spf。終了後も選んだディレクトリで端末を継続|
|Super+B|Firefox|
|Super+H/J/K/L / 矢印|ウィンドウ選択。端では隣のモニターへ|
|Super+Shift+左右|列を移動。端では隣のモニターへ|
|Super+Shift+上下|列内のウィンドウを上下移動|
|Super+Ctrl+H/J/K/L|列・ウィンドウを移動（Vim）|
|Super+Ctrl+Shift+H/J/K/L / 矢印|選択した列またはウィンドウを別モニターへ|
|Super+Alt+H/J/K/L / 矢印|サイズ変更。H/左で幅を縮小、L/右で拡大、K/上で高さを縮小、J/下で拡大|
|Super+- / =|列幅を10%ずつ変更（Niri標準）|
|Super+Shift+- / =|高さを10%ずつ変更（Niri標準）|
|Super+R / Super+Shift+R|列幅プリセットを順送り / 逆送り|
|Super+Ctrl+R|高さを自動に戻す|
|Super+左ドラッグ / 右ドラッグ|ウィンドウ移動 / サイズ変更（Niri標準）|
|Super+G|右隣の列の先頭タイルを、今の列の一番下へ引き込む|
|Super+Shift+G|今の列の一番下のタイルを、右の独立した列へ出す|
|Super+Tab / Super+Shift+Tab|現在の画面のワークスペースを切替|
|Super+Alt+Tab / Super+Alt+Shift+Tab|表示を保持したまま次 / 前のモニターを選択|
|Super+U・PageDown / Super+I・PageUp|次 / 前のワークスペース（Niri標準）|
|Super+Ctrl+U・PageDown / Super+Ctrl+I・PageUp|列を次 / 前のワークスペースへ移動|
|Super+Ctrl+左右 / Super+ホイール上下|ワークスペース切替（Hyprland互換）|
|Super+1…9 / Super+Shift+1…9|ワークスペース選択 / ウィンドウ移動|
|Super+A / Super+O|Overview。Super+H/J/K/Lで選択、Enter/Escで戻る|
|Super+F / Super+Shift+F|列を最大化 / 全画面（Niri標準）|
|Super+Alt+Space|自由配置・タイルを切替（Hyprland互換）|
|Super+Shift+V|自由配置とタイルの間でフォーカスを切替|
|Super+C / Super+W|列を中央へ / タブ表示|
|Super+Q|閉じる。Firefox/Chrome/Vivaldi等は同じ窓で3秒以内に2回|
|Super+Shift+M|現在の壁紙と黒背景を切替。画面別に保持し、黒表示中に選び直した壁紙にも対応|
|Super+Shift+H / Super+Shift+/|ショートカット表示|
|Super+, / Super+Shift+E|Noctalia設定|
|Super+Ctrl+B|コントロールセンター|
|Super+V / N|クリップボード / 通知|
|Super+Shift+S / Print|範囲スクリーンショット|
|Ctrl+Print / Alt+Print|画面全体 / 選択中のウィンドウを撮影|
|Super+Escape / Ctrl+Alt+L|ロック（黒背景）|
|Super+Ctrl+Escape|リモート操作アプリ等によるショートカットの占有を切替|
|Ctrl+Alt+Delete|ログアウト（確認あり）|
|Alt+Tab / Alt+Shift+Tab|ウィンドウ切替|

タイルが列に1枚だけの場合、高さは画面いっぱいになります。`Super+G` で右隣の列からタイルを引き込み、同じ列のタイル間で高さを配分できます。`Super+Shift+G` は列の一番下のタイルを外へ出します。右隣がない場合の引き込み、1枚しかない列からの分離は何もしません。以前の `Super+[` / `Super+]` の兼用操作は廃止しました。独立して縦横のサイズを変えたい場合は `Super+Alt+Space` で自由配置へ切り替えてください。

Overviewでも **Superを押しながらH/J/K/L** で操作します。H/Lは左右の列、J/Kは列内の上下を選び、端まで進むと次・前のワークスペースへ移ります。通常画面のJ/Kは列内の上下を選び、端では隣のモニターへ移ります。修飾なしのH/J/K/Lは通常の文字入力を維持し、OverviewではNiri標準の矢印キーも使えます。

`Super+Alt+Tab` は各モニターのワークスペース・タイル配置・スクロール位置を保ち、選択する画面だけを切り替えます。モニター数の増減にも追従して循環します。順番は物理的な左右ではなくNiriのモニター順で、`Shift` を加えると逆順です。

別のデスクトップ内でNiriをウィンドウとして起動した場合、Niri標準では上表の `Super` が `Alt` になります。ログイン画面からNerdiを選んだ通常のセッションではWindowsキーを使います。

## 調整・更新・復元

Noctaliaの設定画面から透過、Dock、天気、画面ごとの明るさを調整できます。天気は初期値Tallinn、摂氏、30分更新です。**Settings → Location** で変更できます。IP位置推定は無効です。

**画面録画**はランチャーの「画面録画 (Nerdi)」で開きます。モニターを選び、必要に応じて「PCの再生音を含める」をオンにして録画を開始します。「録画停止」で動画フォルダーにH.264のMP4を保存します。DolphinはNerdiからも既定の動画プレーヤーを開けます。セットアップはKDEのアプリ一覧を認識できるようにし、既存のファイル関連付けを引き継ぎます。

**モニター配置**は `Super+P` またはランチャーの「モニター配置」（英語では **Monitor Layout**）で開きます。画面をドラッグして適用・確認すると、nwg-displays が `~/.config/niri/monitor.kdl` に配置を保存します。再ログイン・再導入後も使えます。

**キーボード配列**はシステムのXKB設定を使います。Plasmaでユーザー固有の配列を有効にしている場合、セットアップ時にその配列・バリアントを読み込みます。標準のFcitx5プロファイルの直接入力にも先頭の配列を反映します。日本語入力は `Ctrl+Space` でMozcに切り替えます。

バー右側の半円アイコンから、アプリ別の透過率と背景ぼかしを変更できます。設定はその場で反映され、再ログイン・再導入後も保持されます。

設定の優先順位:

- `~/.config/noctalia/nerdi.toml`: このリポジトリの初期設定。
- `~/.local/state/noctalia/settings.toml`: Noctaliaの画面から変更した内容。再導入時も保持。
- `~/.config/niri/outputs.kdl` / `local.kdl`: モニター・個別設定用。再導入時も保持。既定の `config.kdl` は管理対象。
- `~/.config/niri/nerdi-opacity.kdl`: 透過・ぼかしパネルの設定。`local.kdl` の最後から読み込み、再導入時も保持。

```bash
git pull --ff-only
python3 setup.py --apply
nerdi doctor
```

直前のデスクトップ設定へ戻すには `nerdi rollback`。バックアップは `~/.local/state/nerdi/backups/`。導入後に手編集されたファイルは上書きせず停止します。共通ツール側のバックアップは `~/.local/state/hyprnerd/bootstrap-backups/` にあります。復元はデスクトップ設定が対象で、OSパッケージのアンインストールは行いません。

開発用の `--skip-packages` はシステムへの変更を省きます。`--skip-runtime --runtime-prefix PATH` で事前ビルド済みランタイムを利用できます。これらの省略オプションでは、必要なパッケージとログインセッション登録を別途用意してください。

ログイン画面にNerdiが出ない場合は `nerdi doctor` を実行してください。ログイン項目・起動ファイル・Noctaliaの共有ライブラリ不足も確認します。Ubuntu/Kubuntuでシステムへの登録を後回しにした場合は、リポジトリ内から次を実行します。

```bash
sudo apt-get install -y --no-install-recommends --no-remove libjemalloc2 xdg-desktop-portal-gnome
sudo python3 scripts/configure-session.py --apply
nerdi doctor
```

セッション名は **Nerdi (Niri + Noctalia)** です。登録操作だけでは今のデスクトップは切り替わりません。次回ログイン時に選択してください。`--skip-packages` を使った場合も、ログイン登録が未完了ならセットアップは完了扱いにしません。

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
