#!/usr/bin/env bash
set -e

source "/opt/ros/${ROS_DISTRO:-jazzy}/setup.bash"

if [ -f "${FLEET_ROOT:-/workspace}/fleet_ws/install/setup.bash" ]; then
  source "${FLEET_ROOT:-/workspace}/fleet_ws/install/setup.bash"
fi

# Robô real: na rede do TurtleBot4 do CIn a descoberta do DDS por multicast não
# chega ao PC (19/11/2026). Com ROBOT_IP e CycloneDDS, gera um XML com o robô
# como peer unicast, a menos que CYCLONEDDS_URI já tenha sido definido à mão.
# ROBOT_UNICAST=false (ou ROBOT_DDS_UNICAST=false) desliga.
# Ver docs/ufpe/robo_real_unicast.md.
_unicast_off=false
case "${ROBOT_UNICAST:-true}" in false|0|no|off) _unicast_off=true ;; esac
case "${ROBOT_DDS_UNICAST:-true}" in false|0|no|off) _unicast_off=true ;; esac

if [ -n "${ROBOT_IP:-}" ] && [ -z "${CYCLONEDDS_URI:-}" ] \
   && [ "${RMW_IMPLEMENTATION:-}" = "rmw_cyclonedds_cpp" ] \
   && [ "${_unicast_off}" != "true" ]; then
  cdds_xml="$(python3 "${FLEET_ROOT:-/workspace}/fleet_ws/scripts/cyclone_unicast.py" \
    --from-env --out /tmp/fleet_cyclonedds_robot.xml || true)"
  if [ -n "${cdds_xml}" ] && [ -f "${cdds_xml}" ]; then
    export CYCLONEDDS_URI="file://${cdds_xml}"
  fi
fi

exec "$@"
