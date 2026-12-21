// Fixed synthetic E2SM-RC records only. No E2AP or application transport.
#include "ocudu/asn1/e2sm/e2sm_rc_ies.h"
#include <iostream>
#include <stdexcept>

template <class T> void cycle(int size)
{
  ocudu::byte_buffer raw, out;
  for (int i = 0; i < size; ++i) {
    int b = std::cin.get();
    if (b == EOF || !raw.append(static_cast<uint8_t>(b))) {
      throw std::runtime_error("incomplete record");
    }
  }
  T item;
  asn1::cbit_ref reader(raw);
  if (item.unpack(reader) != asn1::OCUDUASN_SUCCESS || reader.distance() != 8 * size) {
    throw std::runtime_error("incomplete decode");
  }
  asn1::json_writer json;
  item.to_json(json);
  asn1::bit_ref writer(out);
  if (item.pack(writer) != asn1::OCUDUASN_SUCCESS || writer.distance() != 8 * int(out.length())) {
    throw std::runtime_error("incomplete encode");
  }
  // The parent checks the native JSON and compares the returned bytes in memory.
  constexpr char hex[] = "0123456789abcdef";
  std::cout << "{\"value\":" << json.to_string() << ",\"encoded\":\"";
  for (auto b : out) {
    std::cout << hex[b >> 4] << hex[b & 15];
  }
  std::cout << "\"}";
}

int main()
{
  try {
    std::cout << "[";
    for (int i = 0; i < 103; ++i) {
      if (i != 0) std::cout << ",";
      std::cout << "[";
      cycle<asn1::e2sm::e2sm_rc_ctrl_hdr_s>(8);
      std::cout << ",";
      cycle<asn1::e2sm::e2sm_rc_ctrl_msg_s>(79);
      std::cout << "]";
    }
    std::cout << "]\n";
    if (std::cin.get() != EOF || !std::cout) return 2;
  } catch (const std::exception& exc) {
    std::cerr << exc.what() << "\n";
    return 1;
  }
}
