use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Read, Write};
use std::os::unix::net::UnixStream;
use std::time::Duration;

pub fn verify(pin: &str) -> bool {
    if pin.is_empty() || pin.len() > 128 {
        return false;
    }
    UnixStream::connect("/run/kain/auth.sock")
        .and_then(|stream| exchange(stream, pin))
        .unwrap_or(false)
}

fn exchange(mut stream: UnixStream, pin: &str) -> std::io::Result<bool> {
    let timeout = Some(Duration::from_secs(5));
    stream.set_read_timeout(timeout)?;
    stream.set_write_timeout(timeout)?;
    let req = json!({"cmd":"authenticate","args":{"user":"kain","secret":pin,"kind":"pin"}});
    writeln!(stream, "{req}")?;
    let mut line = Vec::new();
    BufReader::new(stream)
        .take(8192)
        .read_until(b'\n', &mut line)?;
    if !line.ends_with(b"\n") {
        return Ok(false);
    }
    let response: Value = serde_json::from_slice(&line)?;
    let result = &response["result"];
    Ok(response["ok"] == true
        && result["ok"] == true
        && result["method"] == "pin"
        && result["profile"] == "primary"
        && result["duress"] == false)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_primary_success_unlocks() {
        for (reply, allowed) in [
            (
                json!({"ok":true,"result":{"ok":true,"method":"pin","profile":"primary","duress":false}}),
                true,
            ),
            (json!({"ok":true,"result":{"ok":false}}), false),
            (
                json!({"ok":true,"result":{"ok":true,"method":"pin","profile":"decoy","duress":true}}),
                false,
            ),
            (json!({"ok":false}), false),
            (json!({"ok":true}), false),
        ] {
            let (client, mut server) = UnixStream::pair().unwrap();
            writeln!(server, "{reply}").unwrap();
            assert_eq!(exchange(client, "1234").unwrap(), allowed);
        }
    }
}
