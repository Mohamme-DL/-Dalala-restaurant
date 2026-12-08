// يشغّل خادم الشبكة الحقيقي (DalalaCore) للاختبار: QrRun.exe <port> <key> <dir> <qrRoot>
using System; using System.Threading; using DalalaRestaurant;
class QrRun { static void Main(string[] a) {
  var s = new NetServer(int.Parse(a[0]), a[1], a[2], (k, m) => Console.Error.WriteLine("EVENT " + k + " " + m));
  s.QrRoot = a.Length > 3 ? a[3] : ""; if (a.Length > 4) s.QrGapMs = int.Parse(a[4]); if (a.Length > 5) s.QrMaxPerIp = int.Parse(a[5]); s.Listen(); Console.WriteLine("listening"); Thread.Sleep(Timeout.Infinite); } }
