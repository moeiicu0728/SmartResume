using System;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

// 独立的官网窗口。仅使用页面已呈现的公开职位，不读取登录表单或 Cookie。
class BossCli : Form {
    readonly WebView2 view = new WebView2 { Dock = DockStyle.Fill };
    const string OriginUrl = "https://www.zhipin.com";
    const string ReadCards = @"(() => {
      if(location.origin!=='https://www.zhipin.com'||!/^\/web\/geek\/jobs?\/?$/.test(location.pathname)
         ||new URL(location.href).searchParams.get('query')!==decodeURIComponent('__QUERY__'))return null;
      const rows=new Map();
      for(const link of document.querySelectorAll('a[href*=""/job_detail/""]')){
        const url=new URL(link.href);
        const id=url.pathname.match(/^\/job_detail\/([\w~-]{1,128})\.html$/);
        if(url.origin!==location.origin||!id||!link.getClientRects().length) continue;
        const c=link.closest('.job-card-wrapper,.job-card-box,.job-card-wrap,li')||link;
        const text=s=>(c.querySelector(s)?.innerText||'').trim().slice(0,128);
        const jobName=text('.job-name,.job-name-text')||text('.job-title')||link.innerText.trim().split('\n')[0].slice(0,128);
        if(!jobName||rows.has(id[1]))continue;
        const salary=text('.salary,.job-salary');
        rows.set(id[1],{encryptJobId:id[1],jobName,brandName:text('.company-name,.boss-name-company'),
          cityName:text('.job-area,.job-area-wrapper,.company-location'),
          salaryDesc:/[\uE000-\uF8FF]/.test(salary)?'':salary,
          skills:Array.from(c.querySelectorAll('.job-tags span,.job-tag-list li'))
             .map(t=>t.innerText.trim()).filter(Boolean).slice(0,20)});
        if(rows.size>=50)break;
      }
      return [...rows.values()];
    })()";
    int code=1;
    static bool Safe(string url) {
        Uri u;
        return Uri.TryCreate(url,UriKind.Absolute,out u) && u.Scheme=="https" && u.IsDefaultPort && u.Host=="www.zhipin.com";
    }
    async Task Start(string query) {
        var profile=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SmartResumeDesktop","BossWeb");
        var env=await CoreWebView2Environment.CreateAsync(null,profile);
        await view.EnsureCoreWebView2Async(env);
        var core=view.CoreWebView2;
        core.Settings.IsWebMessageEnabled=false;
        core.Settings.IsPasswordAutosaveEnabled=false;
        core.NavigationStarting+=(s,e)=>e.Cancel=!Safe(e.Uri);
        core.NewWindowRequested+=(s,e)=>e.Handled=true;
        core.DownloadStarting+=(s,e)=>e.Cancel=true;
        core.PermissionRequested+=(s,e)=>e.State=CoreWebView2PermissionState.Deny;
        if(query==null) {
            core.Navigate(OriginUrl+"/web/user/");
            code=0;
            return;
        }
        core.Navigate(OriginUrl+"/web/geek/job?query="+Uri.EscapeDataString(query));
        string previous=null;
        for(int i=0;i<35 && !IsDisposed;i++) {
            await Task.Delay(500);
            if(IsDisposed)return;
            if(core.Source.StartsWith(OriginUrl+"/web/user/",StringComparison.Ordinal))break;
            if(!core.Source.StartsWith(OriginUrl+"/web/geek/job",StringComparison.Ordinal))continue;
            var rows=await core.ExecuteScriptAsync(ReadCards.Replace("__QUERY__",Uri.EscapeDataString(query)));
            if(rows!=null && rows.StartsWith("[{")) {
                if(previous!=rows && i<34) { previous=rows; continue; }
                Console.WriteLine(rows);
                code=0;
                Close();
                return;
            }
        }
        if(!IsDisposed) {
            Console.Error.WriteLine(core.Source.StartsWith(OriginUrl+"/web/user/")?"LOGIN_REQUIRED":"NO_VERIFIED_CARDS");
            Close();
        }
    }
    [STAThread] static int Main(string[] args) {
        Console.OutputEncoding=new UTF8Encoding(false);
        bool login=args.Length==1 && args[0]=="login";
        if(!login && (args.Length!=3 || args[0]!="search" || args[2]!="--json" ||
            !Regex.IsMatch(args[1],@"\A\w[\w .+#/-]{0,39}\z") || Regex.IsMatch(args[1],@"\d{6}"))) {
            Console.Error.WriteLine("boss login | boss search KEYWORD --json");
            return 2;
        }
        Application.EnableVisualStyles();
        using(var form=new BossCli()) {
            form.Text=login?"智历 · BOSS 直聘官网登录后请关闭窗口":"智历 · BOSS 直聘官网搜索";
            form.Width=1180; form.Height=780;
            form.Controls.Add(form.view);
            form.Shown+=async (s,e)=>{
                try { await form.Start(login?null:args[1]); }
                catch(Exception ex) { Console.Error.WriteLine(ex.GetType().Name); if(!form.IsDisposed)form.Close(); }
            };
            Application.Run(form);
            return form.code;
        }
    }
}
