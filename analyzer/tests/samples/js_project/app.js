var count = 0;

function unusedHelper(value) {
  return value;
}

function compare(a, b) {
  if (a == b) {
    return eval("1 + 1");
  }
  return count;
}

module.exports = { compare };
