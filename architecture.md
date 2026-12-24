# 公開サイトの構成と改善方針

既存の静的HTML5サイト。トップ index.html、privacy.html、column/ の3記事、assets/ogp.png、sitemap.xml、robots.txt。フレームワーク・依存パッケージ・配信元は変更しない。GitHub jfepa/morido-zero の main がGitHub Pages公開元。SEO下書きブランチ seo/search-social-metadata を基に差分を積み上げ、mainへの反映は別途承認する。

## デザイン

既存の森林緑（#0f4a35）・橙色と白地の地域相談窓口デザインを継承する。明確な見出し、余白、読みやすい日本語組版を優先。相談CTAを維持しつつ電話・メールを同じ導線に配置する。狭い画面ではブランドとナビゲーションを縦に配置し、タップ領域を確保する。動きの軽減設定を尊重し、フォーカスとアンカー位置を明確にする。

## 再現性・検証

scripts/update_seo.py がメタ情報とsitemapのみを再生成。unittestでメタ情報、リンク・アンカー、連絡先、FAQ本文とJSON-LD整合を検証する。別途PlaywrightとChromiumで公開前後の320/375/390/768/1280pxの表示・はみ出し・相談アンカー到達を読取検証する。公開フォームへ入力・送信しない。GA4等は新設しない。検証結果は内部運用プロジェクトに保存する。
