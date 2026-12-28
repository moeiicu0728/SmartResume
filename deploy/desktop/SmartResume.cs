using System;
using System.IO;
using System.Text;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using System.Threading;
using System.Threading.Tasks;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly:System.Reflection.AssemblyVersion("1.1.0.0")]
[assembly:System.Reflection.AssemblyProduct("SmartResume")]
[assembly:System.Reflection.AssemblyTitle("智历 SmartResume")]

class DesktopWindow : Form {
    const string Product = "智历 SmartResume";
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string Home = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SmartResumeDesktop");
    readonly Label progress = new Label();
    readonly WebView2 web = new WebView2();
    readonly Process service = new Process();
    bool started, closing, complete;
    IntPtr job;
    string[] keys;
    string origin;

    // 窗口异常退出时，系统同时回收本实例的 Java、Python 和数据库进程。
    [DllImport("kernel32.dll")] static extern IntPtr CreateJobObject(IntPtr attr, string name);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr job, int type, IntPtr data, uint length);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    void TrackProcess() {
        job = CreateJobObject(IntPtr.Zero,null);
        // JOBOBJECT_EXTENDED_LIMIT_INFORMATION，安装包限定 Win64。
        var info = new byte[144];
        info[17] = 0x20; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        var ptr = Marshal.AllocHGlobal(info.Length);
        try {
            Marshal.Copy(info,0,ptr,info.Length);
            if(job == IntPtr.Zero || !SetInformationJobObject(job,9,ptr,(uint)info.Length)
                || !AssignProcessToJobObject(job,service.Handle)) throw new InvalidOperationException();
        } finally { Marshal.FreeHGlobal(ptr); }
    }

    static string[] Credentials() {
        Directory.CreateDirectory(Home);
        string file = Path.Combine(Home,"instance.bin");
        if(!File.Exists(file)) {
            if(Directory.Exists(Path.Combine(Home,".local","mysql8","data"))) throw new InvalidDataException();
            var parts = new string[6];
            using(var rng = RandomNumberGenerator.Create()) {
                for(int i=0;i<parts.Length;i++){
                    var data = new byte[i==5 ? 18 : 36];
                    rng.GetBytes(data);
                    parts[i] = Convert.ToBase64String(data).Replace('+','-').Replace('/','_');
                }
            }
            byte[] encrypted = ProtectedData.Protect(Encoding.ASCII.GetBytes(String.Join(",",parts)),null,DataProtectionScope.CurrentUser);
            using(var output = new FileStream(file, FileMode.CreateNew, FileAccess.Write)) output.Write(encrypted,0,encrypted.Length);
        }
        return Encoding.ASCII.GetString(ProtectedData.Unprotect(File.ReadAllBytes(file),null,DataProtectionScope.CurrentUser)).Split(',');
    }

    public DesktopWindow() {
        Text = Product;
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(1240,820);
        MinimumSize = new Size(840,600);
        BackColor = Color.FromArgb(248,250,252);
        progress.Dock = DockStyle.Fill;
        progress.TextAlign = ContentAlignment.MiddleCenter;
        progress.Font = new Font("Microsoft YaHei UI",13);
        progress.ForeColor = Color.FromArgb(79,70,229);
        progress.Text = "智历 SmartResume\r\n\r\n正在准备工作台…";
        web.Dock = DockStyle.Fill;
        web.Visible = false;
        Controls.Add(web);
        Controls.Add(progress);
        FormClosing += Shutdown;
        Shown += Start;
    }

    async void Start(object sender, EventArgs e) {
        try {
            keys = Credentials();
            var si = new ProcessStartInfo(Path.Combine(Root,"python","python.exe"),"-I -B -X utf8 desktop.py");
            si.UseShellExecute = false;
            si.CreateNoWindow = true;
            si.WorkingDirectory = Root;
            si.RedirectStandardOutput = si.RedirectStandardInput = true;
            si.StandardOutputEncoding = Encoding.UTF8;
            si.EnvironmentVariables.Clear();
            foreach(var k in new[]{"SystemRoot","WINDIR","USERPROFILE","TEMP","TMP","APPDATA","ProgramData","SystemDrive"})
                si.EnvironmentVariables[k] = Environment.GetEnvironmentVariable(k);
            si.EnvironmentVariables["LOCALAPPDATA"] = Path.GetDirectoryName(Home);
            si.EnvironmentVariables["PATH"] = Environment.SystemDirectory;
            service.StartInfo = si;
            service.Start();
            started = true;
            TrackProcess();
            service.StandardInput.WriteLine(String.Join(",",keys));
            string line;
            while((line=await service.StandardOutput.ReadLineAsync()) != null) {
                if(closing) return;
                int port;
                if(line.StartsWith("READY ") && Int32.TryParse(line.Substring(6),out port)) {
                    origin = "http://127.0.0.1:"+port+"/";
                    await OpenWorkspace();
                } else if(line.StartsWith("正在") || line.StartsWith("已发布")) {
                    progress.Text = "智历 SmartResume\r\n\r\n"+line;
                }
            }
            if (!closing) Failed("请重新打开应用，检查磁盘空间及本机数据库。");
        } catch (Exception ex) {
            if(!closing) Failed(ex is WebView2RuntimeNotFoundException ?
                "请安装 Microsoft Edge WebView2 运行时后再试。" :
                "请确认当前 Windows 用户可以访问本机数据目录。\r\n"+ex.GetType().Name);
        }
    }
    async Task OpenWorkspace() {
        var env = await CoreWebView2Environment.CreateAsync(null,Path.Combine(Home,"WebView"));
        await web.EnsureCoreWebView2Async(env);
        if(closing) return;
        var core = web.CoreWebView2;
        core.Settings.IsPasswordAutosaveEnabled = false;
        core.Settings.IsGeneralAutofillEnabled = false;
        core.Settings.AreDevToolsEnabled = false;
        core.NewWindowRequested += (s,e)=>{e.Handled=true;};
        core.NavigationStarting += (s,e)=>{if(!e.Uri.StartsWith(origin,StringComparison.Ordinal))e.Cancel=true;};
        core.NavigationCompleted += (s,e)=>{
            if(!e.IsSuccess) {Failed("工作台加载失败，请重新启动。");return;}
            web.Visible=true; progress.Visible=false; web.Focus();
        };
        core.DocumentTitleChanged += (s,e)=>{ Text = core.DocumentTitle+"    ·    F1 帮助"; };
        web.KeyDown += (s,e)=>{
            if(e.KeyCode == Keys.F1) {
                e.Handled=true;
                BeginInvoke((Action)HelpDialog);
            }
        };
        core.Navigate(origin);
    }
    void HelpDialog() {
        if(MessageBox.Show(this,"首次使用请在登录页选择「立即注册」。\r\n进入工作台后，点击「API 设置」连接个人模型。\r\n\r\n是否查看本机管理员初始账号？请避免在投屏时展示。",Product,
            MessageBoxButtons.YesNo,MessageBoxIcon.Information,MessageBoxDefaultButton.Button2)==DialogResult.Yes)
            MessageBox.Show(this,"admin@demo.invalid\r\n"+keys[5]+"\r\n\r\n修改密码后，初始密码失效。",Product);
    }
    void Failed(string reason) {
        MessageBox.Show(this,reason,Product+" · 启动失败",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        Close();
    }
    async void Shutdown(object sender, FormClosingEventArgs e) {
        if(complete) return;
        e.Cancel = true;
        if(closing) return;
        closing = true;
        web.Visible = false;
        progress.Text = "正在关闭本地服务，请稍候…";
        progress.Visible = true;
        await Task.Yield();
        if(started && !service.HasExited) {
            service.StandardInput.Close();
            await Task.Run(()=>service.WaitForExit(30000));
        }
        if(job!=IntPtr.Zero) CloseHandle(job);
        complete = true;
        Close();
    }
    [STAThread] static void Main() {
        bool first;
        using(var mutex=new Mutex(true,@"Local\SmartResumeDesktop.1",out first)){
            if(!first) { MessageBox.Show("智历已在运行，请从任务栏切换到工作台。",Product);return; }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new DesktopWindow());
        }
    }
}
