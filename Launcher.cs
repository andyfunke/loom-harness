using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
class Launcher {
 [STAThread] static int Main(){
   string root=AppDomain.CurrentDomain.BaseDirectory;
   var info=new ProcessStartInfo(Path.Combine(root,"runtime","pythonw.exe"),"-E -s -B -X utf8 loom.py");
   info.WorkingDirectory=root;
   info.UseShellExecute=false;
   info.CreateNoWindow=true;
   try{
     using(var proc=Process.Start(info)){
       proc.WaitForExit();
       if(proc.ExitCode!=0)MessageBox.Show("The local runtime exited with code "+proc.ExitCode+".","Loom");
       return proc.ExitCode;
     }
   }catch(Exception e){MessageBox.Show(e.Message,"Loom");return 1;}
 }
}
