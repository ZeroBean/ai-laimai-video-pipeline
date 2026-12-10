// 镜头表：sh(id, 起秒, 止秒, { src, ss: 入点秒, m: 'full'|'fill'|'rot'|'blur'|'img', cx: 裁切中心(按1920宽) })
const V = '../素材/视频/';
const SH = [];
function sh(id, a, b, o) { SH.push(Object.assign({ id, a, b, rate: 1, m: 'full', cx: 960 }, o)); }
(function () {
  sh('s1',    0.00,   8.06, { src: V + 'a16z_altman.mp4', ss: 78.16,  m: 'full', cx: 860 });
  sh('s2a',   8.06,  17.40, { src: V + 'a16z_altman.mp4', ss: 93.75,  m: 'full', cx: 1040 });
  sh('s2b',  17.40,  21.88, { m: 'img' });
  sh('s3a',  21.88,  29.97, { src: V + 'a16z_altman.mp4', ss: 707.05, m: 'full', cx: 1015 });
  sh('s3b',  29.97,  38.54, { src: V + 'a16z_altman.mp4', ss: 726.45, m: 'full', cx: 1015 });
  sh('s4a',  38.54,  42.30, { src: V + 'a16z_altman.mp4', ss: 738.29, m: 'full', cx: 1040 });
  sh('s4b',  42.30,  47.88, { m: 'img' });
  sh('s4c',  47.88,  50.95, { src: V + 'a16z_altman.mp4', ss: 747.63, m: 'fill' });
  sh('s5a0', 50.95,  51.95, { src: V + 'a16z_altman.mp4', ss: 408.75, m: 'fill' });
  sh('s5a1', 51.95,  58.28, { src: V + 'a16z_altman.mp4', ss: 409.75, m: 'full', cx: 1040 });
  sh('s5b',  58.28,  64.80, { m: 'img' });
  sh('s5c',  64.80,  73.17, { src: V + 'a16z_altman.mp4', ss: 422.60, m: 'full', cx: 1040 });
  sh('s6a',  73.17,  92.06, { src: V + 'a16z_altman.mp4', ss: 588.85, m: 'full', cx: 1040 });
  sh('s6b',  92.06, 105.99, { src: V + 'a16z_altman.mp4', ss: 614.55, m: 'full', cx: 1040 });
  sh('outro', 105.99, TOTAL, { src: V + 'a16z_altman.mp4', ss: 628.28, m: 'full', cx: 1040 });
})();
const SHID = Object.fromEntries(SH.map(s => [s.id, s]));
window.SH = SH; window.SHID = SHID;
