function totalPrice(items) {
  var total = 0;
  for (var i = 0; i < items.length; i++) {
    if (items[i].price == null) {
      continue;
    }
    total += items[i].price * items[i].qty;
  }
  return total;
}

module.exports = { totalPrice };
