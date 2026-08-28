"""M8 — measure real TPM/RPM ceilings per registered provider (CHECKLIST P2 Block 6).

Block 6 shipped `router.measure_rate_limit()` but could only ever have measured one
provider: at P0 the operator's call left the key pool at a single Qwen key. #16's
`python-dotenv` fix later surfaced that the `.env` actually carries **three** working
deployments (`qwen`, `github`, `deepseek_maas`), so the "genuinely partial, not swept
under" note on that checklist line is now closable for the slots that have keys.

This script measures every *registered* provider and writes the result to
`m8_rate_limits.json`. Unregistered slots are reported as unmeasured — deliberately
not guessed, same posture as `measure_rate_limit()` returning None for a provider that
isn't in the router.

Honest about what this is: a coarse latency-derived RPM estimate from a handful of
minimal requests, not a saturation stress test. It turns "unmeasured arithmetic" into
"at least one real measurement point per keyed provider", which is what M8 asked for.
"""
import json
import sys
import time

sys.path.insert(0, '.')
from agent import router   # noqa: E402

N_REQUESTS = 5
PING = [{'role': 'user', 'content': 'Reply with the single word: ok'}]

def main():
    registered = router.registered_providers()
    reg_names = {p['name'] for p in registered}
    all_names = [p['name'] for p in router.PROVIDER_SPECS]
    print(f"registered: {sorted(reg_names)}")
    print(f"unregistered (no key, not measured): {sorted(set(all_names) - reg_names)}")

    results, t_start = {}, time.time()
    for spec in registered:
        name = spec['name']
        # One single-deployment router per provider so litellm's own group-level
        # failover can't silently answer from a *different* provider and pollute
        # the measurement — the whole point is a per-provider number.
        r = router.build_router(providers=[spec], num_retries=0)
        print(f"\n--- measuring {name} ({N_REQUESTS} requests) ---")
        t0 = time.time()
        try:
            res = router.measure_rate_limit(r, name, n_requests=N_REQUESTS,
                                            messages=PING, max_tokens=5)
        except Exception as e:
            res = {'provider_id': name, 'error': f'{type(e).__name__}: {e}'}
        res['measured_wall_clock_s'] = time.time() - t0
        results[name] = res
        print(json.dumps(res, indent=2, default=str))

    out = {
        'n_requests_per_provider': N_REQUESTS,
        'registered_and_measured': sorted(reg_names),
        'unregistered_not_measured': sorted(set(all_names) - reg_names),
        'total_wall_clock_s': time.time() - t_start,
        'results': results,
        'caveat': ('Coarse latency-derived RPM estimate from %d minimal requests per '
                   'provider, not a saturation stress test. errors>0 on a row means '
                   'that provider rejected or failed the ping — read the row, do not '
                   'read the rpm estimate alone.' % N_REQUESTS),
    }
    with open('m8_rate_limits.json', 'w') as f:
        json.dump(out, f, indent=2, default=str)
    print("\nwrote m8_rate_limits.json")

if __name__ == '__main__':
    main()
