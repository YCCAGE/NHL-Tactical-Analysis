# RC4 mandatory dual-source pregame research

GitHub is the historical evidence/cache and audit trail, not the exclusive source of truth. Every pregame analysis MUST use both the stored packet and fresh external research, even if the packet looks complete. Start both paths concurrently when possible; batch searches by slate and then by matchup. Do not wait for GitHub if a usable packet cannot be retrieved. Do not restart all historical calculations at final refresh.

## Always check externally for each fixture
- NHL official schedule/gamecenter: exact game ID, start, venue, game state; exclude already started games.
- Current starting goalies, latest line combinations, scratches/injuries, coach/club announcements; prefer official team/NHL reports and timestamped reliable local reporting. Daily Faceoff is a candidate source, not automatically independent of the reporter it cites.
- Recent five/ten actual games and meaningful deployment changes, both teams' 5v5 trends, current opponent context, and special teams; use NHL official results and dated MoneyPuck/Natural Stat Trick or comparable data when available. Check definitions, game windows and whether regular-time or full-game.
- Compare the strongest countercase on each side with current evidence. Do not use odds, market movement, consensus picks, or post-start outcomes as performance evidence.

## Evidence arbitration
Record game ID, side, field, value, source URL or GitHub snapshot/path, observation time, publication time when known, and state. Use VERIFIED_OFFICIAL, SOURCE_REPORTED, PROJECTED, CONFLICT, SEARCHED_NOT_FOUND, NOT_SEARCHED, STALE, or RETRY_REQUIRED as appropriate. Search absence is not confirmation of absence. A newer claim is not automatically more reliable; compare authority, time, sample and definitions. Do not count syndicated reports or identical underlying data as independent corroboration. Keep both sides of unresolved conflicts. A confirmed official lineup supersedes stale projections; exact numbers with incompatible definitions must not be blended. Do not fill missing numerical values from guesses. Retain usable evidence from other fields when one source fails.

## Speed and fallback
Use cached historical data to avoid redundant calculations. Independently search volatile data for both sides of all games, then search missing, stale, or decision-changing evidence in targeted parallel batches. Set a final cutoff before the user's betting deadline; time budget depends on slate size and user-supplied deadline. Mark unverified gaps; rank defensible directions without requiring every field. No automatic PASS due to absent cache, prices, or a single missing factor. Never claim an unchecked field is unavailable. Preserve 60-minute 3WAY, no OT-inclusive substitution. Log provenance and strongest opposing evidence for each decision. Test-only packets remain test-only until production authorization; no fabricated confirmation or claims of having searched if tools fail.
