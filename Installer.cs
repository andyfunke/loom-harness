using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;
using System.Text;
class Installer {
  static string Hash(Stream f) {
    using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant();
  }
  static void Verify(string root) {
    foreach(var line in File.ReadAllLines(Path.Combine(root,"FILES.sha256"))){
      string path=Path.Combine(root,line.Substring(66));
      using(var f=File.OpenRead(path)) if(Hash(f)!=line.Substring(0,64))throw new IOException("Changed component "+line.Substring(66));
    }
  }
  [STAThread] static int Main(string[] args) {
    bool batch=args.Length==2 && args[0]=="--extract";
    try{
      var asm=Assembly.GetExecutingAssembly();
      using(var zip=asm.GetManifestResourceStream("payload")){
        string id=Hash(zip).Substring(0,12);
        string root=batch?Path.GetFullPath(args[1]):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Loom","Versions",id);
        if(!batch && MessageBox.Show("Install this local development build in "+root+"?\nIt has not passed product acceptance.","Loom · Development",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 2;
        if(!Directory.Exists(root)){
          string stage=root+"-"+Guid.NewGuid().ToString("N")+".partial";
          Directory.CreateDirectory(stage);
          zip.Position=0;
          using(var file=new ZipArchive(zip,ZipArchiveMode.Read,true))file.ExtractToDirectory(stage);
          Verify(stage);
          Directory.Move(stage,root);
        }else{
          zip.Position=0;
          using(var file=new ZipArchive(zip,ZipArchiveMode.Read,true))
          using(var a=file.GetEntry("FILES.sha256").Open())
          using(var b=File.OpenRead(Path.Combine(root,"FILES.sha256")))
            if(Hash(a)!=Hash(b))throw new IOException("Existing directory belongs to another version");
          Verify(root);
        }
        if(!batch){
          var dest=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"Loom Desktop.lnk");
          dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
          dynamic link=shell.CreateShortcut(dest);
          link.TargetPath=Path.Combine(root,"Loom.exe");link.WorkingDirectory=root;link.Save();
          MessageBox.Show("Installed. Open Loom Desktop from Start.","Loom");
        }
      }
      return 0;
    }catch(Exception e){if(!batch)MessageBox.Show(e.Message,"Loom · Installation failed");return 1;}
  }
}
