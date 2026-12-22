# Testing conventions

## Contents

- [Structure](#structure)
- [Writing tests](#writing-tests)

## Structure

- **Mirror the source package layout under the test tree.** Tests for a module sit in the matching test package, with one shared fixture module per package; a reader can find the tests for a file without searching.
- **Use the standard library's test framework only.** The project carries no test dependencies; a new test library is a project decision, not a convenience.

## Writing tests

- **Test one behavior per test.** Set up one situation, make one call, and check the outcome it promises (with as many assertions as that outcome needs); a failure then names the single behavior that broke.
- **Name each test after the behavior it checks.** The name should read as a sentence about what is given and what should happen, so a failure report states the problem before the file is opened.
- **Test through the public contract.** Call exported functions and check only what they return or raise, not private helpers or internal steps; a behavior-preserving refactor should not break the tests.
- **Keep each test independent and deterministic.** Each test builds its own setup and uses temporary directories or fakes for I/O, with no clock, randomness, sleeps or shared state; any test runs alone and in any order.
- **Cover the edges as well as the happy path.** For each behavior, test the ordinary case, the boundaries (none, one, maximum) and the invalid input, because those are where the rules break first.
