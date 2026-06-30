/**
 * QQ空间说说导出 · API直连版（浏览器控制台脚本）
 * =================================================
 * 不依赖 Selenium / ChromeDriver，直接调用 QQ空间内部接口
 *   emotion_cgi_msglist_v6
 * 分页拉取全部说说，含正文、发表时间、配图、评论、点赞、定位等完整字段。
 * 相比模拟浏览器滚动翻页：更快、更稳、字段更全、不触发滚动反爬。
 *
 * 使用方法
 * --------
 * 1. 用浏览器登录自己的 QQ空间 (https://user.qzone.qq.com/你的QQ号)
 * 2. 按 F12 打开开发者工具 → Console 面板
 * 3. 把本文件全部内容粘贴进去，回车
 * 4. 跑完会自动下载 qzone_shuoshuo_backup.json
 *
 * 特性
 * ----
 * - 自动从 cookie 的 p_skey 计算 g_tk 签名，自动识别 uin
 * - 限频(501/非JSON)时自动退避重试，最多6次
 * - 进度实时存入 window.__qzoneBackup，中途断了重跑本脚本会自动续传
 * - 无论成功还是中断，最后都会把已抓到的数据下载下来
 *
 * 说明：脚本只在你自己的浏览器本地运行，读取 cookie 仅用于本地计算签名，
 *       不会把任何凭据外传。请仅用于导出自己账号的数据。
 */
(async () => {
  // ===== 1. 计算 g_tk（从 p_skey，回退 skey）与识别 uin =====
  const getCookie = n => (document.cookie.match('(^|;)\\s*' + n + '\\s*=\\s*([^;]+)') || [])[2] || '';
  const bkn = key => { let h = 5381; for (const c of key) h += (h << 5) + c.charCodeAt(0); return h & 0x7fffffff; };
  const g_tk = bkn(getCookie('p_skey') || getCookie('skey'));
  const uin = (location.pathname.match(/\/(\d+)/) || [])[1] || getCookie('uin').replace(/\D/g, '');
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const base = 'https://user.qzone.qq.com/proxy/domain/taotao.qq.com/cgi-bin/emotion_cgi_msglist_v6';
  console.log('uin =', uin, ' g_tk =', g_tk);
  if (!uin || !g_tk) { console.error('未能取得 uin 或 g_tk，请确认已登录自己的QQ空间页面'); return; }

  // 断点续传：复用已抓到的
  const all = window.__qzoneBackup || (window.__qzoneBackup = []);
  let pos = all.length, total = null;
  const num = 20;
  console.log('从 pos =', pos, '开始');

  // 带退避重试的单页抓取
  async function fetchPage(pos) {
    for (let attempt = 1; attempt <= 6; attempt++) {
      const url = `${base}?uin=${uin}&ftype=0&sort=0&pos=${pos}&num=${num}`
        + `&replynum=100&callback=_pre&code_version=1&format=jsonp&need_private_comment=1&g_tk=${g_tk}`;
      const txt = await (await fetch(url, { credentials: 'include' })).text();
      try {
        return JSON.parse(txt.replace(/^\s*_pre\s*\(/, '').replace(/\);?\s*$/, ''));
      } catch (e) {
        const wait = 3000 * attempt; // 被限频 → 等待递增
        console.warn(`pos=${pos} 第${attempt}次返回非JSON(可能限频)，等 ${wait / 1000}s 重试…`);
        await sleep(wait);
      }
    }
    throw new Error('pos=' + pos + ' 重试6次仍失败');
  }

  // ===== 2. 分页拉取 =====
  try {
    while (true) {
      const json = await fetchPage(pos);
      if (json.subcode !== 0 && json.code !== 0) { console.error('登录态可能失效：', json); break; }
      const list = json.msglist || [];
      if (total === null) { total = json.total; console.log('说说总数 =', total); }
      all.push(...list);
      console.log(`已抓 ${all.length}/${total}`);
      pos += num;
      if (!list.length || all.length >= total) break;
      await sleep(1500); // 温柔一点，避免限频
    }
  } catch (e) {
    console.error('中断了，已抓到的存在 window.__qzoneBackup，稍后重跑本脚本可续传：', e);
  }

  // ===== 3. 下载（成功或中断都把手里的存出来）=====
  const blob = new Blob([JSON.stringify(all, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'qzone_shuoshuo_backup.json';
  a.click();
  console.log('✅ 已触发下载，当前共', all.length, '条');
})();
