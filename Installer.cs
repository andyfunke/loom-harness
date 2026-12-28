using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;

class Installer {
  static string Hash(Stream f) {
    using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant();
  }
  static bool Matches(string path,string sha) {
    if(!File.Exists(path))return false;
    using(var f=File.OpenRead(path))return Hash(f)==sha;
  }
  static void CheckPath(string path) {
    for(string p=path;p!=null;p=Path.GetDirectoryName(p)){
      if((File.Exists(p)||Directory.Exists(p))&&(File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)
        throw new IOException("Refusing a redirected path: "+p);
    }
  }
  static void CheckTree(string path,HashSet<string> allowed) {
    foreach(string p in Directory.EnumerateFileSystemEntries(path)){
      if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)
        throw new IOException("Refusing a redirected path: "+p);
      if(allowed!=null&&!allowed.Contains(p))throw new IOException("Unmanaged content: "+p);
      if(Directory.Exists(p))CheckTree(p,allowed);
    }
  }
  static void Service(ZipArchive zip,string root,string action) {
    // The embedded manifest is authoritative. Never accept file names from the installation.
    string manifest=Path.Combine(root,"FILES.sha256");
    string receipt;
    using(var stream=zip.GetEntry("FILES.sha256").Open())receipt=Hash(stream);
    if(!Matches(manifest,receipt))throw new IOException("Missing or different version manifest. Use a new folder.");
    var allowed=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
    allowed.Add(manifest);
    using(var reader=new StreamReader(zip.GetEntry("FILES.sha256").Open())){
      string line;
      while((line=reader.ReadLine())!=null){
        string name=line.Substring(66);
        string path=Path.GetFullPath(Path.Combine(root,name));
        string sha=line.Substring(0,64);
        if(!path.StartsWith(root+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
          throw new IOException("Invalid component path");
        allowed.Add(path);
        for(string d=Path.GetDirectoryName(path);d!=root;d=Path.GetDirectoryName(d))allowed.Add(d);
        if(Matches(path,sha))continue;
        if(action!="--repair")throw new IOException("Changed component "+name);
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        string temp=path+"."+Guid.NewGuid().ToString("N")+".partial";
        try{
          zip.GetEntry(name).ExtractToFile(temp);
          if(!Matches(temp,sha))throw new IOException("Invalid replacement "+name);
          if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
        }finally{if(File.Exists(temp))File.Delete(temp);}
      }
    }
    if(action=="--uninstall"){
      CheckTree(root,allowed);
      // Leave anything added after verification untouched.
      foreach(string p in allowed)if(p!=manifest&&File.Exists(p))File.Delete(p);
      foreach(string p in allowed.OrderByDescending(x=>x.Length))if(Directory.Exists(p))Directory.Delete(p);
      File.Delete(manifest);
      Directory.Delete(root);
    }
  }
  [STAThread] static int Main(string[] args) {
    bool batch=args.Length!=0;
    try{
      if(batch&&(args.Length!=2||!new[]{"--extract","--repair","--uninstall"}.Contains(args[0])))return 2;
      using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload")){
        string id=Hash(stream).Substring(0,12);
        string home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Loom");
        string root=batch?Path.GetFullPath(args[1]).TrimEnd('\\','/'):Path.Combine(home,"Versions",id);
        if(!Path.IsPathRooted(root)||root.Length<=3)throw new IOException("Invalid installation folder");
        CheckPath(root);
        string action=batch?args[0]:"--extract";
        if(!batch){
          if(Directory.Exists(root)){
            var choice=MessageBox.Show("Close Loom first.\nYes: verify and repair this version.\nNo: uninstall this version.\nCancel: leave unchanged.\n"+root,"Loom",MessageBoxButtons.YesNoCancel);
            if(choice==DialogResult.Cancel)return 2;
            action=choice==DialogResult.Yes?"--repair":"--uninstall";
            if(action=="--uninstall"&&MessageBox.Show("Remove this version? Your profile will be retained unless you explicitly remove it separately.","Loom",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 2;
          }else if(MessageBox.Show("Install this local development build in "+root+"?\nIt has not passed product acceptance.","Loom",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 2;
        }
        stream.Position=0;
        using(var zip=new ZipArchive(stream,ZipArchiveMode.Read,true)){
          if(!Directory.Exists(root)){
            if(action!="--extract")throw new IOException("Installation missing");
            string stage=root+"-"+Guid.NewGuid().ToString("N")+".partial";
            Directory.CreateDirectory(stage);
            zip.ExtractToDirectory(stage);
            Service(zip,stage,action);
            Directory.Move(stage,root);
          }else{
            CheckTree(root,null);
            Service(zip,root,action);
          }
        }
        if(!batch){
          string dest=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"Loom Desktop.lnk");
          dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
          dynamic link=shell.CreateShortcut(dest);
          string target=Path.Combine(root,"Loom.exe");
          if(action=="--uninstall"){
            if(File.Exists(dest)&&String.Equals((string)link.TargetPath,target,StringComparison.OrdinalIgnoreCase))File.Delete(dest);
            string profile=Path.Combine(home,"Profile");
            if(Directory.Exists(profile)&&MessageBox.Show("Permanently delete the shared profile, all conversations, exports and settings for ALL Loom versions?\n"+profile,"Loom",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)==DialogResult.Yes){
              CheckPath(profile);
              CheckTree(profile,null);
              Directory.Delete(profile,true);
            }
          }else{
            link.TargetPath=target;link.WorkingDirectory=root;link.Save();
            MessageBox.Show("Verified. Open Loom Desktop from Start.","Loom");
          }
        }
      }
      return 0;
    }catch(Exception e){if(!batch)MessageBox.Show(e.Message,"Loom · Installation failed");return 1;}
  }
}
