# nerdi

Niri + Noctalia によるデスクトップ環境。水色のアクセント、半透明の浮遊バー、自動表示 Dock を備え、[hyprnerd](https://github.com/hama6767/hyprnerd) の配色・壁紙・CLI ツール群と CachyOS 由来のアニメーションを引き継いでいます。

![Nerdi Rice demo](docs/rice.gif)

[静止画](docs/screenshot.png)

## インストール

対応環境: **x86_64 の Arch / CachyOS、Ubuntu 24.04 / 26.04**（既存の Hyprland 環境と併用可能）

事前に `git` と `python3` を用意してください。

```bash
git clone [https://github.com/hama6767/nerdi.git](https://github.com/hama6767/nerdi.git)
cd nerdi
python3 setup.py --check
python3 setup.py --apply

```

完了後、ログイン画面のセッション一覧から **Nerdi (Niri + Noctalia)** を選んでログインします。

* **Arch / CachyOS:** 公式リポジトリから `niri`・`noctalia`・`xwayland-satellite` を導入します。
* **Ubuntu:** ランタイムを `~/.local/opt/nerdi-runtime` にビルドします（初回は時間と数 GB の空き容量が必要です）。
* CLI・エディタ等の共通ツールだけ入れる場合は `python3 setup.py --apply --foundation-only` を実行します。

## 主な構成

* **デスクトップ:** Niri（横スクロール・モニター別ワークスペース）、Noctalia 5（バー、Dock、ランチャー、通知、クリップボード、画面録画）
* **ツール群:** Kitty、Neovim (LazyVim)、LazyGit、LazyDon、spf、Atuin、ripgrep、fd、tree-sitter（`hyprnerd` の共通ブートストラップから導入）
* **入力・周辺:** Fcitx5 + Mozc (`Ctrl+Space`)、nwg-displays (`Super+P`)、`nerdi ssh`（GitHub SSH 設定）

Ubuntu 26.04 では Mozc に [Mozc-UT](https://utuhiro78.github.io/linuxplayers/mozc-ut.html) の日本語 Wikipedia・人名・地名・SudachiDict の4辞書を組み込みます。初回は数分かかります。既存環境に辞書だけを追加する場合は `python3 scripts/mozc_ut.py` を実行し、ログインし直してください。キー配列・入力切替・個人辞書はそのまま使えます。

Ubuntu の更新で `mozc-server` が新しい版に置き換わった場合は、同じコマンドで更新版に辞書を追加できます。標準辞書に戻すには `sudo apt-get install --reinstall mozc-server` を実行してログインし直してください。

## 主な操作

`Super` は Windows キーです。全一覧は `Super+Shift+H` で確認できます。

| キー | 動作 |
| --- | --- |
| `Super+Enter` / `Super+T` | ターミナル (Kitty) |
| `Super+D` / `Super+Space` | アプリランチャー |
| `Super+E` / `Super+Ctrl+E` | Dolphin / spf |
| `Super+B` | Firefox |
| `Super+Q` | ウィンドウを閉じる（ブラウザーは3秒以内に2回） |
| `Super+H/J/K/L` / 矢印 | フォーカス移動 |
| `Super+Shift+矢印` / `Super+Ctrl+H/J/K/L` | 列・ウィンドウ移動 |
| `Super+Alt+H/J/K/L` / `-`・`=` / `R` | サイズ変更・幅プリセット |
| `Super+G` / `Super+Shift+G` | 右隣のタイルを列へ結合 / 分離 |
| `Super+F` / `Super+Shift+F` | 列の最大化 / 全画面 |
| `Super+Alt+Space` | フローティング切替 |
| `Super+A` / `Super+O` | Overview |
| `Super+Tab` / `Super+1…9` | ワークスペース切替 |
| `Super+Alt+Tab` | モニター切替 |
| `Super+Shift+S` / `Print` | 範囲スクリーンショット |
| `Super+P` | モニター配置 (nwg-displays) |
| `Super+,` | Noctalia 設定 |
| `Super+Shift+M` | 壁紙と黒背景の切替 |
| `Super+Escape` / `Ctrl+Alt+Delete` | ロック / ログアウト |

## 設定・更新・復元

* **カスタマイズ:** 外観・天気・Dock は Noctalia 設定（`Super+,`）、透過・ぼかしはバー右端のアイコンから変更できます。Niri の個別設定は `~/.config/niri/outputs.kdl` と `local.kdl` に書いてください（再導入時も保持されます）。
* **更新:**
```bash
git pull --ff-only
python3 setup.py --apply
nerdi doctor

```


* **復元:** `nerdi rollback` で直前のデスクトップ設定へ戻します（バックアップ先: `~/.local/state/nerdi/backups/`）。
* **検証:** `python3 scripts/check.py`（Niri 環境内では `--native` を追加）

## 出典・ライセンス

* [Niri](https://github.com/niri-wm/niri) / [Noctalia](https://github.com/noctalia-dev/noctalia)
* [CachyOS niri settings](https://github.com/CachyOS/cachyos-niri-settings)（余白・角丸・アニメーション）
* [JaKooLit](https://github.com/JaKooLit) 由来の既存 hyprnerd 環境（壁紙・フォント・配色）

コードは **GPL-3.0-or-later** です。壁紙・フォントはそれぞれの配布元の規約に従います。
