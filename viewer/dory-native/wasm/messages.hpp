
struct glue_msg_gdn_req
{
  GLUE_HANDLER("dgdn_req")
  GLUE_FIELD(raw, frame)
};

struct glue_msg_gdn_res
{
  GLUE_HANDLER("dgdn_res")
  GLUE_FIELD(str, event)
  GLUE_FIELD(raw, record)
};
