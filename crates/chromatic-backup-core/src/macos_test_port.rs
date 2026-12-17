//! Darwin PTYs reject IOSSIOSPEED and do not share the serialport crate's
//! cached baud rate. Model only that setting and keep real PTY I/O and timeouts.
use serialport::{
    ClearBuffer, DataBits, FlowControl, Parity, Result, SerialPort, StopBits, TTYPort,
};
use std::io::{self, Read, Write};
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicU32, Ordering},
};
use std::time::Duration;

pub(crate) struct TestPort {
    tty: TTYPort,
    speed: Arc<AtomicU32>,
}

pub(crate) fn test_ports() -> (TestPort, TestPort) {
    // ptsname uses shared storage on Darwin. Keep the client on the slave end
    // so tcdrain waits for outgoing data in the same direction as a real port.
    static PAIR_LOCK: Mutex<()> = Mutex::new(());
    let _guard = PAIR_LOCK.lock().unwrap();
    let (device, client) = TTYPort::pair().unwrap();
    let speed = Arc::new(AtomicU32::new(client.baud_rate().unwrap()));
    let wrap = |tty| TestPort {
        tty,
        speed: speed.clone(),
    };
    (wrap(client), wrap(device))
}

impl Read for TestPort {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        self.tty.read(buf)
    }
}

impl Write for TestPort {
    fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
        self.tty.write(buf)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.tty.flush()
    }
}

impl SerialPort for TestPort {
    fn baud_rate(&self) -> Result<u32> {
        Ok(self.speed.load(Ordering::SeqCst))
    }

    fn set_baud_rate(&mut self, rate: u32) -> Result<()> {
        self.speed.store(rate, Ordering::SeqCst);
        Ok(())
    }

    fn name(&self) -> Option<String> {
        self.tty.name()
    }
    fn data_bits(&self) -> Result<DataBits> {
        self.tty.data_bits()
    }
    fn flow_control(&self) -> Result<FlowControl> {
        self.tty.flow_control()
    }
    fn parity(&self) -> Result<Parity> {
        self.tty.parity()
    }
    fn stop_bits(&self) -> Result<StopBits> {
        self.tty.stop_bits()
    }
    fn timeout(&self) -> Duration {
        self.tty.timeout()
    }
    fn set_data_bits(&mut self, bits: DataBits) -> Result<()> {
        self.tty.set_data_bits(bits)
    }
    fn set_flow_control(&mut self, flow: FlowControl) -> Result<()> {
        self.tty.set_flow_control(flow)
    }
    fn set_parity(&mut self, parity: Parity) -> Result<()> {
        self.tty.set_parity(parity)
    }
    fn set_stop_bits(&mut self, bits: StopBits) -> Result<()> {
        self.tty.set_stop_bits(bits)
    }
    fn set_timeout(&mut self, timeout: Duration) -> Result<()> {
        self.tty.set_timeout(timeout)
    }
    fn write_request_to_send(&mut self, level: bool) -> Result<()> {
        self.tty.write_request_to_send(level)
    }
    fn write_data_terminal_ready(&mut self, level: bool) -> Result<()> {
        self.tty.write_data_terminal_ready(level)
    }
    fn read_clear_to_send(&mut self) -> Result<bool> {
        self.tty.read_clear_to_send()
    }
    fn read_data_set_ready(&mut self) -> Result<bool> {
        self.tty.read_data_set_ready()
    }
    fn read_ring_indicator(&mut self) -> Result<bool> {
        self.tty.read_ring_indicator()
    }
    fn read_carrier_detect(&mut self) -> Result<bool> {
        self.tty.read_carrier_detect()
    }
    fn bytes_to_read(&self) -> Result<u32> {
        self.tty.bytes_to_read()
    }
    fn bytes_to_write(&self) -> Result<u32> {
        self.tty.bytes_to_write()
    }
    fn clear(&self, buffer: ClearBuffer) -> Result<()> {
        self.tty.clear(buffer)
    }
    fn try_clone(&self) -> Result<Box<dyn SerialPort>> {
        self.tty.try_clone()
    }
    fn set_break(&self) -> Result<()> {
        self.tty.set_break()
    }
    fn clear_break(&self) -> Result<()> {
        self.tty.clear_break()
    }
}
