// CPU used by processes outside one process tree, from two `ps` samples.

// `ps -A -o pid=,ppid=,time=` gives one process a line, its CPU time as [[hours:]minutes:]seconds.
export function parse(text) {
  const processes = new Map();
  for (const line of text.trim().split("\n")) {
    const [pid, ppid, time] = line.trim().split(/\s+/);
    processes.set(Number(pid), { ppid: Number(ppid), seconds: time.split(":").reduce((total, part) => total * 60 + Number(part), 0) });
  }
  return processes;
}

// CPU seconds spent between two samples by everything that is neither `root` nor under it.
export function outsideSeconds(before, after, root) {
  const inTree = (pid) => {
    for (const seen = new Set(); pid > 0 && !seen.has(pid); pid = after.get(pid)?.ppid ?? 0) {
      if (pid === root) return true;
      seen.add(pid);
    }
    return false;
  };
  let total = 0;
  // A process that is new in `after` started in between, so all its time belongs to the interval.
  for (const [pid, { seconds }] of after) if (!inTree(pid)) total += Math.max(0, seconds - (before.get(pid)?.seconds ?? 0));
  return total;
}
