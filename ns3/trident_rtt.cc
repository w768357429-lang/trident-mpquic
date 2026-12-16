/* TRIDENT ns-3 cross-check: request/echo application with per-request latency.
 *
 * Two nodes, two P2P paths, MPQUIC.  The client sends fixed-size requests at a
 * fixed open-loop interval; the server echoes each framed request on the same
 * bidirectional QUIC stream (id 1).  Every request keeps its send time, so the
 * client reports mean/p50/p95/p99/max RTT and deadline-miss ratio after warm-up.
 *
 * QUIC is a byte stream: Recv() may return part of a request or several
 * requests at once, so both directions reassemble fixed-length frames.
 *
 * Scratch experiment only; it does not modify the ns-3 module.
 */
#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/quic-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/applications-module.h"

#include <algorithm>
#include <cstring>
#include <map>
#include <random>
#include <sstream>
#include <string>
#include <vector>

using namespace ns3;

static const uint8_t MAGIC[4] = {'T', 'R', 'D', '1'};
static const uint8_t BULK_MAGIC[4] = {'B', 'L', 'K', '1'};
static const uint32_t HDR_LEN = 12;
// Sequence-number bit that marks a duplicated request copy.
static const uint32_t DUP_FLAG = 0x40000000u;

struct ReqRec
{
  double tSend;
  bool accepted;
  bool done;
  double rtt;
  ReqRec () : tSend (0), accepted (false), done (false), rtt (-1.0) {}
};

static Ptr<Packet>
MakeRequest (uint32_t size, uint32_t seq)
{
  std::vector<uint8_t> buf (size, 0);
  std::memcpy (buf.data (), MAGIC, 4);
  std::memcpy (buf.data () + 4, &seq, 4);
  std::memcpy (buf.data () + 8, &size, 4);
  return Create<Packet> (buf.data (), size);
}

static Ptr<Packet>
MakeBulkFrame (uint32_t size, uint32_t seq)
{
  std::vector<uint8_t> buf (size, 0);
  std::memcpy (buf.data (), BULK_MAGIC, 4);
  std::memcpy (buf.data () + 4, &seq, 4);
  std::memcpy (buf.data () + 8, &size, 4);
  return Create<Packet> (buf.data (), size);
}

/* Extract one complete frame from the byte accumulator.  Returns null while
 * more bytes are needed.  Resynchronises by dropping one byte on bad magic. */
static Ptr<Packet>
NextFrame (Ptr<Packet> &acc, uint32_t &seq, bool &isRequest)
{
  while (acc && acc->GetSize () >= 4)
    {
      uint8_t magic[4];
      acc->CopyData (magic, 4);
      bool req = std::memcmp (magic, MAGIC, 4) == 0;
      bool bulk = std::memcmp (magic, BULK_MAGIC, 4) == 0;
      if (!req && !bulk)
        {
          acc->RemoveAtStart (1);
          continue;
        }
      isRequest = req;
      if (acc->GetSize () < HDR_LEN)
        {
          return nullptr;
        }
      uint8_t hdr[HDR_LEN];
      acc->CopyData (hdr, HDR_LEN);
      uint32_t len = 0;
      std::memcpy (&seq, hdr + 4, 4);
      std::memcpy (&len, hdr + 8, 4);
      if (len < HDR_LEN || len > 4 * 1024 * 1024)
        {
          acc->RemoveAtStart (1);
          continue;
        }
      if (acc->GetSize () < len)
        {
          return nullptr;
        }
      Ptr<Packet> frame = acc->CreateFragment (0, len);
      acc->RemoveAtStart (len);
      return frame;
    }
  return nullptr;
}

/* ------------------------------- server ------------------------------- */

class EchoReqServer : public Application
{
public:
  static TypeId GetTypeId (void)
  {
    static TypeId tid = TypeId ("ns3::EchoReqServer")
      .SetParent<Application> ()
      .SetGroupName ("Applications")
      .AddConstructor<EchoReqServer> ();
    return tid;
  }

  EchoReqServer ()
    : m_port (9), m_bulkBytes (0), m_bulkPkts (0), m_start (0), m_end (1e9),
      m_echo (true) {}

  /*! \param echo true: echo request frames back; false: drain-only sink used
   *  for the background bulk connection. */
  void Setup (uint16_t port, double measureStart, double measureEnd, bool echo = true)
  {
    m_port = port;
    m_start = measureStart;
    m_end = measureEnd;
    m_echo = echo;
  }

  uint64_t BulkRxBytes (void) const { return m_bulkBytes; }
  uint64_t BulkRxPkts (void) const { return m_bulkPkts; }

protected:
  virtual void StartApplication (void)
  {
    m_rxAcc = Create<Packet> (0);
    TypeId tid = TypeId::LookupByName ("ns3::QuicSocketFactory");
    m_socket = Socket::CreateSocket (GetNode (), tid);
    InetSocketAddress local = InetSocketAddress (Ipv4Address::GetAny (), m_port);
    if (m_socket->Bind (local) == -1)
      {
        NS_FATAL_ERROR ("EchoReqServer: bind failed");
      }
    m_socket->Listen ();
    m_socket->SetRecvCallback (MakeCallback (&EchoReqServer::HandleRead, this));
  }

  virtual void StopApplication (void)
  {
    if (m_socket)
      {
        m_socket->Close ();
        m_socket->SetRecvCallback (MakeNullCallback<void, Ptr<Socket> > ());
        m_socket = 0;
      }
  }

  void HandleRead (Ptr<Socket> socket)
  {
    Ptr<Packet> packet;
    Address from;
    while ((packet = socket->RecvFrom (from)))
      {
        if (packet->GetSize () == 0)
          {
            continue;
          }
        m_rxAcc->AddAtEnd (packet);
        uint32_t seq = 0;
        bool isRequest = false;
        while (Ptr<Packet> frame = NextFrame (m_rxAcc, seq, isRequest))
          {
            if (!isRequest)
              {
                double now = Simulator::Now ().GetSeconds ();
                if (now >= m_start && now <= m_end)
                  {
                    m_bulkBytes += frame->GetSize ();
                    m_bulkPkts++;
                  }
                continue; // drain bulk; never echo it
              }
            if (!m_echo)
              {
                continue; // drain-only sink for the bulk connection
              }
            // Explicit stream 1: SendTo(p,0,from) falls back to the socket's
            // StreamSize attribute (0 on the server), which puts the echo on
            // the handshake stream and never delivers it to the application.
            socket->Send (frame, 1);
          }
      }
  }

private:
  uint16_t m_port;
  uint64_t m_bulkBytes;
  uint64_t m_bulkPkts;
  double m_start;
  double m_end;
  bool m_echo;
  Ptr<Socket> m_socket;
  Ptr<Packet> m_rxAcc;
};

NS_OBJECT_ENSURE_REGISTERED (EchoReqServer);

/* ------------------------------- client ------------------------------- */

class ReqClient : public Application
{
public:
  static TypeId GetTypeId (void)
  {
    static TypeId tid = TypeId ("ns3::ReqClient")
      .SetParent<Application> ()
      .SetGroupName ("Applications")
      .AddConstructor<ReqClient> ();
    return tid;
  }

  ReqClient ()
    : m_peerPort (9), m_interval (MilliSeconds (10)), m_size (300),
      m_streamId (1), m_seq (0), m_txAttempt (0), m_txAccepted (0),
      m_bulk (false), m_bulkPkt (1200), m_bulkSeq (0), m_bulkAttempt (0),
      m_bulkOk (0), m_bulkFail (0), m_bulkBytes (0) {}

  void Setup (Ipv4Address peer, uint16_t port, Time interval, uint32_t size,
              uint32_t streamId = 1)
  {
    m_peer = peer;
    m_peerPort = port;
    m_interval = interval;
    m_size = size;
    m_streamId = streamId;
  }

  void EnableDup (bool on) { m_dup = on; }

  uint64_t DupSent (void) const { return m_dupSent; }

  void EnableBulk (double mbps, uint32_t pkt, uint16_t bulkPort = 10,
                   bool separateConn = true)
  {
    m_bulk = true;
    m_bulkPkt = pkt;
    m_bulkPort = bulkPort;
    m_bulkSeparate = separateConn;
    m_bulkInterval = Seconds (pkt * 8.0 / (mbps * 1e6));
  }

  void ReportBulk (uint32_t sched, uint32_t seed, double measureSeconds)
  {
    double goodput = measureSeconds > 0 ? m_bulkBytes * 8.0 / measureSeconds / 1e6 : 0.0;
    std::cout << "BULK sched=" << sched << " seed=" << seed
              << " interval_ms=" << m_bulkInterval.GetSeconds () * 1000.0
              << " attempt=" << m_bulkAttempt
              << " ok=" << m_bulkOk
              << " fail=" << m_bulkFail
              << " tx_bytes=" << m_bulkBytes
              << " goodput_mbps=" << goodput
              << std::endl;
  }

  void Report (double warmup, double end, double deadlineMs,
               uint32_t sched, uint32_t seed, uint32_t collapse,
               double intervalMs)
  {
    std::vector<double> rtts;
    uint64_t n = 0, misses = 0, unresolved = 0, failed = 0;
    for (std::map<uint32_t, ReqRec>::const_iterator it = m_recs.begin ();
         it != m_recs.end (); ++it)
      {
        const ReqRec &r = it->second;
        if (r.tSend < warmup || r.tSend > end)
          {
            continue;
          }
        n++;
        if (!r.accepted)
          {
            failed++;
            misses++;
            continue;
          }
        if (!r.done)
          {
            unresolved++;
            misses++;
            continue;
          }
        rtts.push_back (r.rtt);
        if (r.rtt * 1000.0 > deadlineMs)
          {
            misses++;
          }
      }

    double mean = 0, p50 = 0, p95 = 0, p99 = 0, mx = 0;
    if (!rtts.empty ())
      {
        std::sort (rtts.begin (), rtts.end ());
        double sum = 0;
        for (size_t i = 0; i < rtts.size (); ++i)
          {
            sum += rtts[i];
          }
        mean = sum / rtts.size () * 1000.0;
        p50 = Quantile (rtts, 0.50) * 1000.0;
        p95 = Quantile (rtts, 0.95) * 1000.0;
        p99 = Quantile (rtts, 0.99) * 1000.0;
        mx = rtts.back () * 1000.0;
      }

    std::cout << "RESULT"
              << " sched=" << sched
              << " seed=" << seed
              << " collapse=" << collapse
              << " interval_ms=" << intervalMs
              << " warmup=" << warmup
              << " end=" << end
              << " n=" << n
              << " rx=" << rtts.size ()
              << " unresolved=" << unresolved
              << " failed=" << failed
              << " miss=" << misses
              << " miss_pct=" << (n ? 100.0 * misses / n : 0.0)
              << " rtt_mean_ms=" << mean
              << " rtt_p50_ms=" << p50
              << " rtt_p95_ms=" << p95
              << " rtt_p99_ms=" << p99
              << " rtt_max_ms=" << mx
              << " deadline_ms=" << deadlineMs
              << std::endl;
  }

protected:
  virtual void StartApplication (void)
  {
    m_rxAcc = Create<Packet> (0);
    TypeId tid = TypeId::LookupByName ("ns3::QuicSocketFactory");
    m_socket = Socket::CreateSocket (GetNode (), tid);
    if (m_socket->Bind () == -1)
      {
        NS_FATAL_ERROR ("ReqClient: bind failed");
      }
    m_socket->Connect (InetSocketAddress (m_peer, m_peerPort));
    m_socket->SetRecvCallback (MakeCallback (&ReqClient::HandleRead, this));
    if (m_bulk && m_bulkSeparate)
      {
        // The two-class load belongs on its own connection: sharing one socket
        // puts every 300 B request behind megabytes of bulk frames, so the
        // scheduler's path choice never applies to the request class.
        m_bulkSocket = Socket::CreateSocket (GetNode (), tid);
        if (m_bulkSocket->Bind () == -1)
          {
            NS_FATAL_ERROR ("ReqClient: bulk bind failed");
          }
        m_bulkSocket->Connect (InetSocketAddress (m_peer, m_peerPort));
      }
    else if (m_bulk)
      {
        m_bulkSocket = m_socket;
      }
    // The stock echo client waits 2 s after Start; with apps started at t=0
    // this puts the first request at t=3 s, after the QUIC handshake.
    m_sendEvent = Simulator::Schedule (Seconds (3.0), &ReqClient::SendNext, this);
    if (m_bulk)
      {
        m_bulkEvent = Simulator::Schedule (Seconds (1.0), &ReqClient::BulkSendNext, this);
      }
  }

  virtual void StopApplication (void)
  {
    Simulator::Cancel (m_sendEvent);
    Simulator::Cancel (m_bulkEvent);
    if (m_bulkSocket && m_bulkSocket != m_socket)
      {
        m_bulkSocket->Close ();
        m_bulkSocket = 0;
      }
    if (m_socket)
      {
        m_socket->Close ();
        m_socket->SetRecvCallback (MakeNullCallback<void, Ptr<Socket> > ());
        m_socket = 0;
      }
  }

  void SendNext (void)
  {
    Ptr<Packet> p = MakeRequest (m_size, m_seq);
    ReqRec rec;
    rec.tSend = Simulator::Now ().GetSeconds ();
    m_recs[m_seq] = rec;
    m_txAttempt++;

    int sent = m_socket->Send (p, m_streamId);
    if (sent > 0)
      {
        m_recs[m_seq].accepted = true;
        m_txAccepted++;
      }

    if (m_dup)
      {
        // TRIDENT-style duplication: the second copy leaves 1 ms later, which
        // gives the per-send path selection its own decision point (round
        // robin then picks the other path; minRTT keeps picking the same one).
        Simulator::Schedule (MilliSeconds (1), &ReqClient::SendDup, this, m_seq);
      }

    m_seq++;
    m_sendEvent = Simulator::Schedule (m_interval, &ReqClient::SendNext, this);
  }

  void SendDup (uint32_t baseSeq)
  {
    Ptr<Packet> p = MakeRequest (m_size, baseSeq | DUP_FLAG);
    m_txAttempt++;
    if (m_socket->Send (p, m_streamId) > 0)
      {
        m_dupSent++;
      }
  }

  void BulkSendNext (void)
  {
    Ptr<Packet> p = MakeBulkFrame (m_bulkPkt, m_bulkSeq);
    m_bulkAttempt++;
    // Bulk uses the client-initiated unidirectional stream 2 on its own
    // connection, so it never shares the bidirectional request stream state
    // with the echo path.
    int sent = m_bulkSocket->Send (p, 2);
    if (sent > 0)
      {
        m_bulkOk++;
        m_bulkBytes += p->GetSize ();
      }
    else
      {
        m_bulkFail++;
      }
    m_bulkSeq++;
    m_bulkEvent = Simulator::Schedule (m_bulkInterval, &ReqClient::BulkSendNext, this);
  }

  void HandleRead (Ptr<Socket> socket)
  {
    Ptr<Packet> packet;
    Address from;
    while ((packet = socket->RecvFrom (from)))
      {
        if (packet->GetSize () == 0)
          {
            continue;
          }
        m_rxAcc->AddAtEnd (packet);
        uint32_t seq = 0;
        bool isRequest = false;
        while (Ptr<Packet> frame = NextFrame (m_rxAcc, seq, isRequest))
          {
            if (!isRequest)
              {
                continue;
              }
            std::map<uint32_t, ReqRec>::iterator it = m_recs.find (seq & ~DUP_FLAG);
            if (it == m_recs.end () || it->second.done)
              {
                continue;
              }
            it->second.done = true;
            it->second.rtt = Simulator::Now ().GetSeconds () - it->second.tSend;
          }
      }
  }

  static double Quantile (const std::vector<double> &v, double q)
  {
    if (v.empty ())
      {
        return 0.0;
      }
    size_t idx = static_cast<size_t> (q * (v.size () - 1));
    if (idx >= v.size ())
      {
        idx = v.size () - 1;
      }
    return v[idx];
  }

private:
  Ipv4Address m_peer;
  uint16_t m_peerPort;
  Time m_interval;
  uint32_t m_size;
  uint32_t m_streamId;
  uint32_t m_seq;
  uint64_t m_txAttempt;
  uint64_t m_txAccepted;
  EventId m_sendEvent;
  bool m_bulk;
  Time m_bulkInterval;
  uint32_t m_bulkPkt;
  uint32_t m_bulkSeq;
  uint64_t m_bulkAttempt;
  uint64_t m_bulkOk;
  uint64_t m_bulkFail;
  uint64_t m_bulkBytes;
  EventId m_bulkEvent;
  uint16_t m_bulkPort = 10;
  bool m_bulkSeparate = true;
  bool m_dup = false;
  uint64_t m_dupSent = 0;
  Ptr<Socket> m_bulkSocket;
  Ptr<Socket> m_socket;
  Ptr<Packet> m_rxAcc;
  std::map<uint32_t, ReqRec> m_recs;
};

NS_OBJECT_ENSURE_REGISTERED (ReqClient);

/* ------------------------------- topology ------------------------------- */

static void
SetRate (Ptr<PointToPointNetDevice> d, std::string r)
{
  d->SetDataRate (DataRate (r));
}

static std::string
RateStr (double mbps)
{
  std::ostringstream os;
  os << mbps << "Mbps";
  return os.str ();
}

static std::string
MsStr (double ms)
{
  std::ostringstream os;
  os << ms << "ms";
  return os.str ();
}

static uint64_t g_linkPkts[2] = {0, 0};
static uint64_t g_linkBytes[2] = {0, 0};
static uint64_t g_rxPkts[2] = {0, 0};
static uint64_t g_rxBytes[2] = {0, 0};

static void
CountLink0 (Ptr<const Packet> p)
{
  g_linkPkts[0]++;
  g_linkBytes[0] += p->GetSize ();
}

static void
CountLink1 (Ptr<const Packet> p)
{
  g_linkPkts[1]++;
  g_linkBytes[1] += p->GetSize ();
}

static void
CountRx0 (Ptr<const Packet> p)
{
  g_rxPkts[0]++;
  g_rxBytes[0] += p->GetSize ();
}

static void
CountRx1 (Ptr<const Packet> p)
{
  g_rxPkts[1]++;
  g_rxBytes[1] += p->GetSize ();
}

int
main (int argc, char *argv[])
{
  uint32_t sched = 0, seed = 1, collapse = 1;
  double simTime = 16.0;
  double intervalMs = 10.0;
  uint32_t pktSize = 300;
  double deadlineMs = 100.0;
  double warmup = 4.0;
  uint16_t port = 9;
  uint32_t streamId = 1;
  std::string scen = "mmwave";
  uint32_t bulk = 0;
  double bulkMbps = 29.7;
  uint32_t bulkPkt = 1200;
  uint16_t bulkPort = 10;
  uint32_t bulkConn = 1;
  uint32_t dup = 0;
  double outageDur = 0.0;
  double outageT0 = 5.0;
  double outageMult = 0.02;
  double collapseT0 = 2.0;
  double collapseJitter = 0.5;
  double collapseDurMin = 0.10;
  double collapseDurMax = 0.45;
  double scale = 1.0;
  uint32_t queuePkts = 100;

  CommandLine cmd;
  cmd.AddValue ("sched", "scheduler id (0 RR, 1 minRTT, 3 BLEST, 4 ECF)", sched);
  cmd.AddValue ("seed", "RNG seed/run", seed);
  cmd.AddValue ("collapse", "inject mmWave rate collapses", collapse);
  cmd.AddValue ("simTime", "simulation time [s]", simTime);
  cmd.AddValue ("intervalMs", "request interval [ms]", intervalMs);
  cmd.AddValue ("pktSize", "request payload size [B]", pktSize);
  cmd.AddValue ("deadlineMs", "request deadline [ms]", deadlineMs);
  cmd.AddValue ("warmup", "measurement warm-up [s]", warmup);
  cmd.AddValue ("streamId", "QUIC stream id (1 = bidirectional)", streamId);
  cmd.AddValue ("scen", "topology: mmwave or asym", scen);
  cmd.AddValue ("bulk", "enable background bulk connection", bulk);
  cmd.AddValue ("bulkMbps", "background bulk target rate [Mb/s]", bulkMbps);
  cmd.AddValue ("bulkPkt", "background bulk packet size [B]", bulkPkt);
  cmd.AddValue ("bulkPort", "server port of the separate bulk connection", bulkPort);
  cmd.AddValue ("bulkConn", "1 = bulk on its own QUIC connection, 0 = same connection as requests", bulkConn);
  cmd.AddValue ("dup", "1 = duplicate each request (second copy 1 ms later)", dup);
  cmd.AddValue ("outageDur", "single mmWave outage duration [s], 0 = disable", outageDur);
  cmd.AddValue ("outageT0", "single mmWave outage start [s]", outageT0);
  cmd.AddValue ("outageMult", "rate multiplier during the outage (0.02 = 2 %)", outageMult);
  cmd.AddValue ("collapseT0", "first blockage start [s]", collapseT0);
  cmd.AddValue ("collapseJitter", "uniform jitter added to the first blockage [s]", collapseJitter);
  cmd.AddValue ("collapseDurMin", "minimum blockage duration [s]", collapseDurMin);
  cmd.AddValue ("collapseDurMax", "maximum blockage duration [s]", collapseDurMax);
  cmd.AddValue ("scale", "capacity scale factor for both paths", scale);
  cmd.AddValue ("queuePkts", "drop-tail queue depth [packets]", queuePkts);
  cmd.Parse (argc, argv);

  RngSeedManager::SetSeed (seed);
  RngSeedManager::SetRun (seed);

  // The stock 128 KB stream buffers fill up whenever a collapse opens a gap in
  // the byte stream; the receiver then drops everything behind the gap until
  // the missing segment is retransmitted.  4 MB covers a full 0.45 s collapse
  // at 20 Mb/s without touching the congestion-control experiment.
  Config::SetDefault ("ns3::QuicStreamBase::StreamSndBufSize",
                      UintegerValue (4 * 1024 * 1024));
  Config::SetDefault ("ns3::QuicStreamBase::StreamRcvBufSize",
                      UintegerValue (4 * 1024 * 1024));
  Config::SetDefault ("ns3::QuicSocketBase::SocketSndBufSize",
                      UintegerValue (4 * 1024 * 1024));
  Config::SetDefault ("ns3::QuicSocketBase::SocketRcvBufSize",
                      UintegerValue (4 * 1024 * 1024));
  Config::SetDefault ("ns3::QuicSocketBase::EnableMultipath", BooleanValue (true));
  Config::SetDefault ("ns3::QuicL4Protocol::SocketType",
                      TypeIdValue (MpQuicCongestionOps::GetTypeId ()));
  Config::SetDefault ("ns3::MpQuicScheduler::SchedulerType", IntegerValue (sched));

  NodeContainer nodes;
  nodes.Create (2);

  QuicHelper stack;
  stack.InstallQuic (nodes);

  double r0 = 20.0, d0 = 15.0, r1 = 60.0, d1 = 8.0;
  if (scen == "asym")
    {
      r0 = 24.0; d0 = 20.0; r1 = 6.0; d1 = 80.0;
    }
  else if (scen != "mmwave")
    {
      NS_FATAL_ERROR ("unknown scen: " << scen << " (use mmwave or asym)");
    }

  r0 *= scale;
  r1 *= scale;
  std::vector<std::string> rate (2), delay (2);
  rate[0] = RateStr (r0);
  delay[0] = MsStr (d0);
  rate[1] = RateStr (r1);
  delay[1] = MsStr (d1);

  std::vector<Ipv4InterfaceContainer> ipv4Ints;
  NetDeviceContainer mmwDevs;
  NetDeviceContainer linkDevs[2];
  for (int i = 0; i < 2; i++)
    {
      PointToPointHelper p2p;
      p2p.SetDeviceAttribute ("DataRate", StringValue (rate[i]));
      p2p.SetChannelAttribute ("Delay", StringValue (delay[i]));
      p2p.SetQueue ("ns3::DropTailQueue", "MaxSize",
                    StringValue (std::to_string (queuePkts) + "p"));
      NetDeviceContainer d = p2p.Install (nodes);
      linkDevs[i] = d;
      if (i == 1)
        {
          mmwDevs = d;
        }
      std::stringstream a;
      a << "10.1." << (i + 1) << ".0";
      Ipv4AddressHelper ip;
      ip.SetBase (a.str ().c_str (), "255.255.255.0");
      ipv4Ints.push_back (ip.Assign (d));
    }

  for (int j = 0; j < 2; j++)
    {
      Ptr<PointToPointNetDevice> d0 =
        DynamicCast<PointToPointNetDevice> (linkDevs[0].Get (j));
      Ptr<PointToPointNetDevice> d1 =
        DynamicCast<PointToPointNetDevice> (linkDevs[1].Get (j));
      d0->TraceConnectWithoutContext ("MacTx", MakeCallback (&CountLink0));
      d1->TraceConnectWithoutContext ("MacTx", MakeCallback (&CountLink1));
      if (j == 0)
        {
          d1->TraceConnectWithoutContext ("MacRx", MakeCallback (&CountRx0));
        }
      else
        {
          d1->TraceConnectWithoutContext ("MacRx", MakeCallback (&CountRx1));
        }
    }

  Ptr<PointToPointNetDevice> mmw0 = DynamicCast<PointToPointNetDevice> (mmwDevs.Get (0));
  Ptr<PointToPointNetDevice> mmw1 = DynamicCast<PointToPointNetDevice> (mmwDevs.Get (1));
  uint32_t nCollapse = 0;
  if (collapse)
    {
      // A deterministic per-seed collapse series shared by every scheduler:
      // first at 2.0 + U(0,0.5) s, duration U(0.10,0.45) s, gap U(1.5,4.0) s.
      // Rate drops to 2 % of the path's nominal rate on BOTH directions.
      std::mt19937 rng (seed * 1000003u + 17u);
      std::uniform_real_distribution<double> phase (0.0, collapseJitter);
      std::uniform_real_distribution<double> dur (collapseDurMin, collapseDurMax);
      std::uniform_real_distribution<double> gap (1.5, 4.0);
      std::string lowRate = RateStr (0.02 * r1);
      std::string fullRate = RateStr (r1);
      double t = collapseT0 + phase (rng);
      while (t < simTime - 0.1)
        {
          double d = dur (rng);
          Simulator::Schedule (Seconds (t), &SetRate, mmw0, lowRate);
          Simulator::Schedule (Seconds (t), &SetRate, mmw1, lowRate);
          Simulator::Schedule (Seconds (t + d), &SetRate, mmw0, fullRate);
          Simulator::Schedule (Seconds (t + d), &SetRate, mmw1, fullRate);
          nCollapse++;
          t += d + gap (rng);
        }
    }

  double end = simTime - 1.0; // avoid truncating in-flight traffic at stop

  // A single outage matching the paper simulator's "outage" event (same start,
  // multiplier and duration) lets both stacks be compared on one impairment
  // schedule instead of on random collapse series.
  if (outageDur > 0.0)
    {
      std::string lowRate = RateStr (outageMult * r1);
      std::string fullRate = RateStr (r1);
      Simulator::Schedule (Seconds (outageT0), &SetRate, mmw0, lowRate);
      Simulator::Schedule (Seconds (outageT0), &SetRate, mmw1, lowRate);
      Simulator::Schedule (Seconds (outageT0 + outageDur), &SetRate, mmw0, fullRate);
      Simulator::Schedule (Seconds (outageT0 + outageDur), &SetRate, mmw1, fullRate);
    }

  Ptr<EchoReqServer> server = CreateObject<EchoReqServer> ();
  server->Setup (port, warmup, end, true);
  nodes.Get (1)->AddApplication (server);
  server->SetStartTime (Seconds (0.0));
  server->SetStopTime (Seconds (simTime));

  // A separate bulk *connection* is enough to take the bulk frames out of the
  // request socket's send queue: this stack allows only one listening endpoint
  // per node (SetListener accepts a single binding), so the bulk connection
  // terminates on the same server port and the server app drains BLK1 frames
  // from whichever clone they arrive on.

  Ptr<ReqClient> client = CreateObject<ReqClient> ();
  client->Setup (ipv4Ints[0].GetAddress (1), port,
                 MilliSeconds (intervalMs), pktSize, streamId);
  if (bulk)
    {
      client->EnableBulk (bulkMbps, bulkPkt, bulkPort, bulkConn != 0);
    }
  if (dup)
    {
      client->EnableDup (true);
    }  nodes.Get (0)->AddApplication (client);
  client->SetStartTime (Seconds (0.0));
  client->SetStopTime (Seconds (simTime));

  Simulator::Stop (Seconds (simTime));
  Simulator::Run ();

  client->Report (warmup, end, deadlineMs, sched, seed, collapse, intervalMs);
  if (bulk)
    {
      client->ReportBulk (sched, seed, end - warmup);
      Ptr<EchoReqServer> sink = server;
      double sinkGoodput = sink->BulkRxBytes () * 8.0 / (end - warmup) / 1e6;
      std::cout << "BULK_RX seed=" << seed
                << " rx_bytes=" << sink->BulkRxBytes ()
                << " rx_pkts=" << sink->BulkRxPkts ()
                << " goodput_mbps=" << sinkGoodput
                << std::endl;
    }
  std::cout << "PARAMS scale=" << scale
            << " wifi_mbps=" << r0
            << " mmw_mbps=" << r1
            << " queue_pkts=" << queuePkts
            << " bulk=" << bulk
            << " bulk_mbps=" << bulkMbps
            << " bulk_conn=" << bulkConn
            << " dup=" << dup
            << " outage_dur=" << outageDur
            << " outage_mult=" << outageMult
            << " collapse_t0=" << collapseT0
            << " collapse_dur=" << collapseDurMin << "-" << collapseDurMax
            << std::endl;
  std::cout << "COLLAPSES seed=" << seed << " n=" << nCollapse << std::endl;
  std::cout << "PATHS wifi_pkts=" << g_linkPkts[0] << " wifi_bytes=" << g_linkBytes[0]
            << " mmw_pkts=" << g_linkPkts[1] << " mmw_bytes=" << g_linkBytes[1]
            << std::endl;
  std::cout << "PATHS_RX wifi_rx_pkts=" << g_rxPkts[0]
            << " wifi_rx_bytes=" << g_rxBytes[0]
            << " mmw_rx_pkts=" << g_rxPkts[1]
            << " mmw_rx_bytes=" << g_rxBytes[1] << std::endl;

  Simulator::Destroy ();
  return 0;
}

