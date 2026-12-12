# 測資清單

這個檔案由 `make_tests.py` 產生。不要手動修改。

三個參考解答（`sol.py`、`sol_input.py`、`sol.c`）的輸出都和 `.out` 完全相同。

| 題目 | 測資 | seed | 輸入行數 | 輸入 bytes | 輸出行數 | 輸出 bytes |
|---|---|---|---:|---:|---:|---:|
| E | small-1 | 範例 | 5 | 32 | 3 | 13 |
| E | small-2 | 101 | 2 | 16 | 3 | 19 |
| E | small-3 | 102 | 21 | 196 | 3 | 15 |
| E | large-1 | 103 | 1,001 | 9,407 | 3 | 16 |
| E | large-2 | 104 | 1,001 | 9,450 | 3 | 23 |
| N | small-1 | 範例 | 6 | 25 | 5 | 23 |
| N | small-2 | 201 | 2 | 23 | 1 | 21 |
| N | small-3 | 202 | 31 | 142 | 30 | 139 |
| N | large-1 | 203 | 100,001 | 2,077,472 | 100,000 | 2,077,465 |
| N | large-2 | 204 | 100,001 | 660,977 | 100,000 | 660,970 |
| S | small-1 | 範例 | 5 | 20 | 2 | 4 |
| S | small-2 | 301 | 1 | 4 | 2 | 4 |
| S | small-3 | 302 | 21 | 117 | 2 | 6 |
| S | large-1 | 303 | 200,001 | 2,355,757 | 2 | 11 |
| S | large-2 | 304 | 200,001 | 2,355,761 | 2 | 9 |

## sha256

重新產生測資之後，用這些值確認內容相同。

| 檔案 | sha256 |
|---|---|
| E/tests/small-1.in | `907ebee7436f6f4d5b428f2f76806ed8aa53f9f64fa6bb43cdb9dd8ad57ff830` |
| E/tests/small-1.out | `913399d290bd9ff158e8eab775c146246bcd8dcaf8cafd2c99a4c0fe8980030b` |
| E/tests/small-2.in | `8b9b3f274f466f2eabadd00adee402cea8ff71fe3d56c982a158aec94e3f9273` |
| E/tests/small-2.out | `dfb8c2f7e309708a342d76ee06dfc3a649aa469da7f048192a1bd1f36b7e8771` |
| E/tests/small-3.in | `4d95c087fdb82fe117f76c0abc1437f910b51081856263640c7dd9eead8f870c` |
| E/tests/small-3.out | `f6c1a2cfe1dea442aa2eb9a65666f65c300994735d5607da46106188a07245cc` |
| E/tests/large-1.in | `1bf043e08c79e425cb429c4876d6361a123bc9286e0c670630dd7eb259360448` |
| E/tests/large-1.out | `6a8ac0504b2bea6085956e447688d1012cefa891bd74f41428df589f8b114429` |
| E/tests/large-2.in | `e071e62ad7cc0c5c5e939cd1b38b38d70f1c0d0d4989abf35dbc8a70e80b7235` |
| E/tests/large-2.out | `384c23c75626764cb69239d4f5a3d710a9701f1650954057730df15969ba8af4` |
| N/tests/small-1.in | `7fe612c15c69c50ca0d0afde49ae2d5006f27ddf1a3d5f97195714ecf155fd47` |
| N/tests/small-1.out | `7e5f082523c94c57af7d52f82fca00805c1050c99c0a5ef053410ba0117cf9f3` |
| N/tests/small-2.in | `141c2b7e34e8e54abe2d1b8a61edab1f345c616a7149c22497b51e6e1011ed5a` |
| N/tests/small-2.out | `f240d875b3c6b122c10efe07c689d0182347c40834942c50a12ecc5c7b011ad8` |
| N/tests/small-3.in | `65a9e166ba37c02aa351a4fe9c1315b8a6f8165d568c7d70cf006dd85bacb440` |
| N/tests/small-3.out | `66968271212276066c01c683fddffb712ad6ececfb051ccd2050bbd8b7b25598` |
| N/tests/large-1.in | `cef8fb554f3efa452389e3b6da6d7cac1b408e63555ce23686f2697544b98ad5` |
| N/tests/large-1.out | `5691f065ec3435c544f4e710ae726093875217ba850cb98dcef85576849e037e` |
| N/tests/large-2.in | `d6df3f34f93d05b3dd19c447012f88b852123018a7436c10e26f890c760226d9` |
| N/tests/large-2.out | `86bdea19ba96a57bb6b91196a96457b171585a2beb33f38635ff25a2f68477ec` |
| S/tests/small-1.in | `8428dd2c6965e0e11f99abe758875e7e223a77e41219f84e673ad619dadce95c` |
| S/tests/small-1.out | `9422b95a5e9325e99b4848aa8d911c6ddf0745dea8d00a54dc8915fa23de5d2f` |
| S/tests/small-2.in | `f4a8ae8e74ddfb896a256de4e3099911dcaa6a9302591713898069b0bcd6e3d7` |
| S/tests/small-2.out | `ad0fadf63cc7cd779ce475e345bf4063565b63a3c2efef1eebc89790aaa6acba` |
| S/tests/small-3.in | `89d47f2951519b2184e77031cee47f3060c65accf54a71ecc606ca4e46b1596a` |
| S/tests/small-3.out | `b9250d5134e952bcba8d98fce24fbe9d9bb94efef0905254e61c70429496e311` |
| S/tests/large-1.in | `c76f848c4c2cdbe61ed8d84c2f24bb771fba615d4a5c79a027e73ec3bcd174f6` |
| S/tests/large-1.out | `c7664262bc616d38288025f498c2298e0bad03e0d56c04c27e9fa2bbfeaca132` |
| S/tests/large-2.in | `66b937645f6a073bbd1acce07eec5d39eec74be8c95c06163a617f86fec48b5c` |
| S/tests/large-2.out | `9bba3e6944034b9da29c19d94f5bc07e9212a5372c29121e8835e078365af02a` |
