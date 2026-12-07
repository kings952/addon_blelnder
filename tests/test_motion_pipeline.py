import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from genesis_mocap.core.motion_pipeline import smooth_landmark_sequence,sample_keyframes,validate_sequence

def pose(x):
    return [[x+i*.001,0.0,0.0,1.0] for i in range(33)]

class MotionPipelineTests(unittest.TestCase):
    def test_smoothing_reduces_single_frame_spike(self):
        seq=[pose(0.0),pose(1.0),pose(0.0)]
        result=smooth_landmark_sequence(seq,0.5)
        self.assertLess(result[1][0][0],1.0)
    def test_keyframe_sampler_keeps_endpoints(self):
        seq=[pose(0),pose(.001),pose(.002),pose(.5),pose(.6)]
        indexes=sample_keyframes(seq,1,.01)
        self.assertEqual(indexes[0],0);self.assertEqual(indexes[-1],len(seq)-1)
    def test_validation_rejects_short_pose(self):
        with self.assertRaises(ValueError):validate_sequence([[ [0,0,0,1] ]])
    def test_validation_accepts_33_points(self):
        self.assertTrue(validate_sequence([pose(0),pose(.1)]))

if __name__=="__main__":unittest.main()
